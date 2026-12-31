"""Initial expiry and promotion intelligence schema

Revision ID: 0001_initial_expiry_promo
Revises:
Create Date: 2026-12-31 09:40:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_expiry_promo"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "expiry_alerts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("location_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("batch_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("ingredient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("ingredient_name", sa.String(200), nullable=False),
        sa.Column("quantity", sa.Numeric(14, 4), nullable=False),
        sa.Column("unit", sa.String(20), nullable=False),
        sa.Column("expiry_date", sa.Date(), nullable=False),
        sa.Column("days_remaining", sa.Integer(), nullable=False),
        sa.Column("alert_level", sa.String(20), nullable=False),
        sa.Column("wastage_risk_score", sa.Numeric(5, 2), nullable=False),
        sa.Column("estimated_loss_value", sa.Numeric(14, 2), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="OPEN"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_expiry_alerts_tenant_id", "expiry_alerts", ["tenant_id"])

    op.create_table(
        "promotion_recommendations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("location_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("ingredient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("ingredient_name", sa.String(200), nullable=False),
        sa.Column("batch_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("offer_description", sa.Text(), nullable=False),
        sa.Column("target_dish_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("target_dish_name", sa.String(200), nullable=False),
        sa.Column("anchor_dish_name", sa.String(200), nullable=True),
        sa.Column("recommended_servings", sa.Integer(), nullable=False),
        sa.Column("estimated_ingredient_utilization", sa.Numeric(14, 4), nullable=False),
        sa.Column("unit", sa.String(20), nullable=False),
        sa.Column("discount_percent", sa.Numeric(5, 2), nullable=False),
        sa.Column("estimated_promo_cost", sa.Numeric(14, 2), nullable=True),
        sa.Column("estimated_revenue", sa.Numeric(14, 2), nullable=True),
        sa.Column("estimated_margin", sa.Numeric(14, 2), nullable=True),
        sa.Column("economics_calculable", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("economics_note", sa.Text(), nullable=True),
        sa.Column("status", sa.String(30), nullable=False, server_default="RECOMMENDED"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_promo_recs_tenant_id", "promotion_recommendations", ["tenant_id"])

    op.create_table(
        "promotion_approvals",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("recommendation_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("promotion_recommendations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("location_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("decision", sa.String(30), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_promo_approvals_rec_id", "promotion_approvals", ["recommendation_id"])


def downgrade() -> None:
    op.drop_table("promotion_approvals")
    op.drop_table("promotion_recommendations")
    op.drop_table("expiry_alerts")
