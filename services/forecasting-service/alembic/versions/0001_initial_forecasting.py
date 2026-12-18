"""Initial forecasting service schema

Revision ID: 0001_initial_forecasting
Revises:
Create Date: 2026-12-18 09:38:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_forecasting"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "forecast_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("location_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("horizon_days", sa.Integer(), nullable=False, server_default=sa.text("7")),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("data_sufficiency", sa.String(40), nullable=False),
        sa.Column("history_days_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("triggered_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_forecast_runs_tenant_id", "forecast_runs", ["tenant_id"])

    op.create_table(
        "forecast_results",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("forecast_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("location_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("target_type", sa.String(20), nullable=False),
        sa.Column("target_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("target_name", sa.String(200), nullable=False),
        sa.Column("forecast_date", sa.Date(), nullable=False),
        sa.Column("horizon_day", sa.Integer(), nullable=False),
        sa.Column("predicted_quantity", sa.Numeric(14, 4), nullable=False),
        sa.Column("actual_quantity", sa.Numeric(14, 4), nullable=True),
        sa.Column("unit", sa.String(20), nullable=False),
        sa.Column("model_name", sa.String(80), nullable=False),
        sa.Column("model_version", sa.String(40), nullable=False),
        sa.Column("data_basis", sa.String(40), nullable=False),
    )
    op.create_index("ix_forecast_results_run_id", "forecast_results", ["run_id"])

    op.create_table(
        "model_metrics",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("forecast_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("location_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("dish_name", sa.String(200), nullable=False),
        sa.Column("model_name", sa.String(80), nullable=False),
        sa.Column("model_version", sa.String(40), nullable=False),
        sa.Column("mae", sa.Numeric(14, 4), nullable=False),
        sa.Column("rmse", sa.Numeric(14, 4), nullable=False),
        sa.Column("mape", sa.Numeric(10, 4), nullable=True),
        sa.Column("wape", sa.Numeric(10, 4), nullable=True),
        sa.Column("sample_size", sa.Integer(), nullable=False),
        sa.Column("is_selected", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("notes", sa.Text(), nullable=True),
    )
    op.create_index("ix_model_metrics_run_id", "model_metrics", ["run_id"])

    op.create_table(
        "replenishment_recommendations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("forecast_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("location_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("ingredient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("ingredient_name", sa.String(200), nullable=False),
        sa.Column("unit", sa.String(20), nullable=False),
        sa.Column("current_usable_stock", sa.Numeric(14, 4), nullable=False),
        sa.Column("predicted_demand", sa.Numeric(14, 4), nullable=False),
        sa.Column("shortage_quantity", sa.Numeric(14, 4), nullable=False),
        sa.Column("recommended_order_quantity", sa.Numeric(14, 4), nullable=False),
        sa.Column("confidence_label", sa.String(40), nullable=False),
        sa.Column("forecast_horizon_days", sa.Integer(), nullable=False),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_replenishment_run_id", "replenishment_recommendations", ["run_id"])


def downgrade() -> None:
    op.drop_table("replenishment_recommendations")
    op.drop_table("model_metrics")
    op.drop_table("forecast_results")
    op.drop_table("forecast_runs")
