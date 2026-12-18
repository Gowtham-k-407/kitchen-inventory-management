from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from kim_common.logging import get_request_id
from app.models import AuditLog


def record_audit_log(
    db: Session,
    *,
    action: str,
    target_type: str,
    target_id: str | None = None,
    actor_user_id: UUID | None = None,
    tenant_id: UUID | None = None,
    location_id: UUID | None = None,
    details: dict[str, Any] | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    entry = AuditLog(
        actor_user_id=actor_user_id,
        tenant_id=tenant_id,
        location_id=location_id,
        action=action,
        target_type=target_type,
        target_id=target_id,
        details_json=details or {},
        ip_address=ip_address,
        request_id=get_request_id(),
    )
    db.add(entry)
    return entry
