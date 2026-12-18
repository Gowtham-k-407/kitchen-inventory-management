from datetime import date
import hashlib
import hmac
import uuid
from uuid import UUID

from kim_contracts.billing import NormalizedSaleRecordDTO
from sqlalchemy import select
from sqlalchemy.orm import Session

from kim_common.errors import ConflictError, NotFoundError, UnauthorizedError
from app.adapters import CsvPOSAdapter, ParsedSaleRow, WebhookPOSAdapter
from app.models import ImportedSale, ImportJob, POSIntegration
from app.schemas import ManualSalesBatchRequest, POSIntegrationCreateRequest


def _hash_secret(secret: str) -> str:
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()


def create_integration(
    db: Session, *, tenant_id: UUID, location_id: UUID, payload: POSIntegrationCreateRequest
) -> POSIntegration:
    existing = db.scalar(
        select(POSIntegration).where(
            POSIntegration.tenant_id == tenant_id,
            POSIntegration.location_id == location_id,
            POSIntegration.provider_name == payload.provider_name.strip(),
        )
    )
    if existing:
        raise ConflictError(f"Integration '{payload.provider_name}' already exists for this location")

    row = POSIntegration(
        tenant_id=tenant_id,
        location_id=location_id,
        provider_name=payload.provider_name.strip(),
        integration_type=payload.integration_type,
        config_json=payload.config_json,
        webhook_secret_hash=_hash_secret(payload.webhook_secret) if payload.webhook_secret else None,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def list_integrations(db: Session, *, tenant_id: UUID, location_id: UUID | None) -> list[POSIntegration]:
    stmt = select(POSIntegration).where(POSIntegration.tenant_id == tenant_id)
    if location_id is not None:
        stmt = stmt.where(POSIntegration.location_id == location_id)
    return list(db.scalars(stmt.order_by(POSIntegration.created_at.desc())).all())


def ingest_parsed_rows(
    db: Session,
    *,
    tenant_id: UUID,
    location_id: UUID,
    source_type: str,
    rows: list[ParsedSaleRow],
    parse_errors: list[dict],
    actor_user_id: UUID | None,
    dish_id_by_name: dict[str, UUID],
    integration_id: UUID | None = None,
    batch_idempotency_key: str | None = None,
) -> ImportJob:
    total = len(rows) + len(parse_errors)
    existing_dedup_keys = set(
        db.scalars(
            select(ImportedSale.dedup_key).where(
                ImportedSale.tenant_id == tenant_id,
                ImportedSale.location_id == location_id,
            )
        ).all()
    )

    job = ImportJob(
        tenant_id=tenant_id,
        location_id=location_id,
        integration_id=integration_id,
        source_type=source_type,
        status="COMPLETED",
        total_records=total,
        failures_json=list(parse_errors),
        failed_records=len(parse_errors),
        actor_user_id=actor_user_id,
    )
    db.add(job)
    db.flush()

    imported_count = 0
    duplicate_count = 0
    seen_in_batch: set[str] = set()

    for r in rows:
        if r.external_reference:
            dedup_key = f"{source_type}:{r.external_reference}"
        elif batch_idempotency_key:
            dedup_key = f"idem:{batch_idempotency_key}:{r.row_index}"
        else:
            dedup_key = f"auto:{uuid.uuid4()}"

        if dedup_key in existing_dedup_keys or dedup_key in seen_in_batch:
            duplicate_count += 1
            continue
        seen_in_batch.add(dedup_key)

        resolved_dish_id = r.dish_id or dish_id_by_name.get(r.dish_name.strip().lower())
        total_amt = (r.quantity_sold * r.unit_price) if r.unit_price is not None else None
        db.add(
            ImportedSale(
                tenant_id=tenant_id,
                location_id=location_id,
                import_job_id=job.id,
                sale_date=r.sale_date,
                dish_id=resolved_dish_id,
                dish_name=r.dish_name.strip(),
                quantity_sold=r.quantity_sold,
                unit_price=r.unit_price,
                total_amount=total_amt,
                source_type=source_type,
                external_reference=r.external_reference,
                dedup_key=dedup_key,
            )
        )
        imported_count += 1

    job.imported_records = imported_count
    job.duplicate_records = duplicate_count
    if imported_count == 0 and len(parse_errors) > 0:
        job.status = "FAILED"
    elif len(parse_errors) > 0:
        job.status = "PARTIAL"
    else:
        job.status = "COMPLETED"

    db.commit()
    db.refresh(job)
    return job


def ingest_manual_sales(
    db: Session,
    *,
    tenant_id: UUID,
    location_id: UUID,
    actor_user_id: UUID,
    payload: ManualSalesBatchRequest,
    dish_id_by_name: dict[str, UUID],
    idempotency_key: str | None = None,
) -> ImportJob:
    parsed = [
        ParsedSaleRow(
            row_index=idx,
            sale_date=item.sale_date,
            dish_id=item.dish_id,
            dish_name=item.dish_name,
            quantity_sold=item.quantity_sold,
            unit_price=item.unit_price,
            external_reference=item.external_reference,
        )
        for idx, item in enumerate(payload.items, start=1)
    ]
    return ingest_parsed_rows(
        db,
        tenant_id=tenant_id,
        location_id=location_id,
        source_type="MANUAL",
        rows=parsed,
        parse_errors=[],
        actor_user_id=actor_user_id,
        dish_id_by_name=dish_id_by_name,
        batch_idempotency_key=idempotency_key,
    )


def ingest_csv_sales(
    db: Session,
    *,
    tenant_id: UUID,
    location_id: UUID,
    actor_user_id: UUID,
    csv_text: str,
    dish_id_by_name: dict[str, UUID],
    idempotency_key: str | None = None,
) -> ImportJob:
    rows, errors = CsvPOSAdapter().parse(csv_text)
    return ingest_parsed_rows(
        db,
        tenant_id=tenant_id,
        location_id=location_id,
        source_type="CSV",
        rows=rows,
        parse_errors=errors,
        actor_user_id=actor_user_id,
        dish_id_by_name=dish_id_by_name,
        batch_idempotency_key=idempotency_key,
    )


def ingest_webhook_sales(
    db: Session,
    *,
    tenant_id: UUID,
    location_id: UUID,
    provider_name: str,
    webhook_secret: str | None,
    events: list[dict],
    actor_user_id: UUID | None,
    dish_id_by_name: dict[str, UUID],
) -> ImportJob:
    integration = db.scalar(
        select(POSIntegration).where(
            POSIntegration.tenant_id == tenant_id,
            POSIntegration.location_id == location_id,
            POSIntegration.provider_name == provider_name.strip(),
            POSIntegration.integration_type == "WEBHOOK",
        )
    )
    if integration is None:
        raise NotFoundError(f"Webhook integration '{provider_name}' not configured for this location")
    if integration.webhook_secret_hash:
        if not webhook_secret or not hmac.compare_digest(_hash_secret(webhook_secret), integration.webhook_secret_hash):
            raise UnauthorizedError("Invalid webhook secret")

    rows, errors = WebhookPOSAdapter().parse(events)
    return ingest_parsed_rows(
        db,
        tenant_id=tenant_id,
        location_id=location_id,
        source_type="WEBHOOK",
        rows=rows,
        parse_errors=errors,
        actor_user_id=actor_user_id,
        dish_id_by_name=dish_id_by_name,
        integration_id=integration.id,
    )


def list_import_jobs(db: Session, *, tenant_id: UUID, location_id: UUID | None) -> list[ImportJob]:
    stmt = select(ImportJob).where(ImportJob.tenant_id == tenant_id)
    if location_id is not None:
        stmt = stmt.where(ImportJob.location_id == location_id)
    return list(db.scalars(stmt.order_by(ImportJob.created_at.desc()).limit(100)).all())


def list_sales(
    db: Session,
    *,
    tenant_id: UUID,
    location_id: UUID | None,
    start_date: date | None = None,
    end_date: date | None = None,
    limit: int = 500,
) -> list[ImportedSale]:
    stmt = select(ImportedSale).where(ImportedSale.tenant_id == tenant_id)
    if location_id is not None:
        stmt = stmt.where(ImportedSale.location_id == location_id)
    if start_date is not None:
        stmt = stmt.where(ImportedSale.sale_date >= start_date)
    if end_date is not None:
        stmt = stmt.where(ImportedSale.sale_date <= end_date)
    return list(db.scalars(stmt.order_by(ImportedSale.sale_date.desc(), ImportedSale.created_at.desc()).limit(limit)).all())


def export_normalized_sales(
    db: Session,
    *,
    tenant_id: UUID,
    location_id: UUID | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
) -> list[NormalizedSaleRecordDTO]:
    sales = list_sales(
        db, tenant_id=tenant_id, location_id=location_id, start_date=start_date, end_date=end_date, limit=5000
    )
    return [
        NormalizedSaleRecordDTO(
            id=s.id,
            tenant_id=s.tenant_id,
            location_id=s.location_id,
            sale_date=s.sale_date,
            dish_id=s.dish_id,
            dish_name=s.dish_name,
            quantity_sold=s.quantity_sold,
            unit_price=s.unit_price,
            total_amount=s.total_amount,
            source_type=s.source_type,
            external_reference=s.external_reference,
        )
        for s in sales
    ]
