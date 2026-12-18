"""Initial billing integration service schema

Revision ID: 0001_initial_billing
Revises:
Create Date: 2026-12-18 09:35:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_billing"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "pos_integrations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("location_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("provider_name", sa.String(120), nullable=False),
        sa.Column("integration_type", sa.String(30), nullable=False),
        sa.Column("status", sa.String(30), nullable=False, server_default="ACTIVE"),
        sa.Column("config_json", sa.JSON(), nullable=False),
        sa.Column("webhook_secret_hash", sa.String(128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("tenant_id", "location_id", "provider_name", name="uq_pos_loc_provider"),
    )
    op.create_index("ix_pos_integrations_tenant_id", "pos_integrations", ["tenant_id"])

    op.create_table(
        "import_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("location_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("integration_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("pos_integrations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("source_type", sa.String(30), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("total_records", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("imported_records", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("duplicate_records", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("failed_records", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("failures_json", sa.JSON(), nullable=False),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_import_jobs_tenant_id", "import_jobs", ["tenant_id"])

    op.create_table(
        "imported_sales",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("location_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("import_job_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("import_jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sale_date", sa.Date(), nullable=False),
        sa.Column("dish_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("dish_name", sa.String(200), nullable=False),
        sa.Column("quantity_sold", sa.Numeric(14, 4), nullable=False),
        sa.Column("unit_price", sa.Numeric(12, 2), nullable=True),
        sa.Column("total_amount", sa.Numeric(14, 2), nullable=True),
        sa.Column("source_type", sa.String(30), nullable=False),
        sa.Column("external_reference", sa.String(180), nullable=True),
        sa.Column("dedup_key", sa.String(220), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("tenant_id", "location_id", "dedup_key", name="uq_sale_dedup"),
        sa.CheckConstraint("quantity_sold > 0", name="ck_sale_qty_positive"),
    )
    op.create_index("ix_imported_sales_forecast", "imported_sales", ["tenant_id", "location_id", "sale_date"])


def downgrade() -> None:
    op.drop_table("imported_sales")
    op.drop_table("import_jobs")
    op.drop_table("pos_integrations")
