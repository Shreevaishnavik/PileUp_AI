"""Initial schema with all tables and indexes

Revision ID: 001_initial
Revises:
Create Date: 2025-01-01 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── shops ──────────────────────────────────────────────────────────────
    op.create_table(
        "shops",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("owner_phone", sa.String(20), nullable=False, unique=True),
        sa.Column("name", sa.Text, nullable=False, server_default="My Shop"),
        sa.Column("city", sa.Text, nullable=True),
        sa.Column("country", sa.String(10), nullable=False, server_default="india"),
        sa.Column("timezone", sa.Text, nullable=False, server_default="Asia/Kolkata"),
        sa.Column("language", sa.String(10), nullable=False, server_default="en"),
        sa.Column("clerk_user_id", sa.Text, unique=True, nullable=True),
        sa.Column("pos_api_key", sa.Text, nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )

    # ── suppliers ──────────────────────────────────────────────────────────
    op.create_table(
        "suppliers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("shop_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("whatsapp_number", sa.String(20), nullable=True),
        sa.Column("email", sa.Text, nullable=True),
        sa.Column("items_supplied", postgresql.ARRAY(sa.Text), nullable=True),
        sa.Column("lead_time_days", sa.Integer, nullable=False, server_default="3"),
    )
    op.create_index("ix_suppliers_shop_id", "suppliers", ["shop_id"])

    # ── skus ───────────────────────────────────────────────────────────────
    op.create_table(
        "skus",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("shop_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("unit", sa.String(30), nullable=False, server_default="piece"),
        sa.Column("current_stock", sa.Float, nullable=False, server_default="0"),
        sa.Column("reorder_point", sa.Float, nullable=False, server_default="0"),
        sa.Column("supplier_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True),
        sa.Column("is_perishable", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("shelf_life_days", sa.Integer, nullable=True),
        sa.Column("unit_price", sa.Float, nullable=False, server_default="0"),
    )
    op.create_index("ix_skus_shop_id", "skus", ["shop_id"])

    # ── sales ──────────────────────────────────────────────────────────────
    op.create_table(
        "sales",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("shop_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sku_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("skus.id", ondelete="CASCADE"), nullable=False),
        sa.Column("qty_sold", sa.Float, nullable=False),
        sa.Column("sale_date", sa.Date, nullable=False),
        sa.Column("source", sa.String(20), nullable=False, server_default="manual"),
        sa.CheckConstraint("source IN ('csv','pos','manual','ocr')", name="ck_sales_source"),
    )
    op.create_index("ix_sales_shop_sku_date", "sales", ["shop_id", "sku_id", "sale_date"])

    # ── forecasts ──────────────────────────────────────────────────────────
    op.create_table(
        "forecasts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("shop_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sku_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("skus.id", ondelete="CASCADE"), nullable=False),
        sa.Column("week_start", sa.Date, nullable=False),
        sa.Column("predicted_qty", sa.Float, nullable=False),
        sa.Column("lower_bound", sa.Float, nullable=False),
        sa.Column("upper_bound", sa.Float, nullable=False),
        sa.Column("claude_adjustment", sa.Float, nullable=True),
        sa.Column("claude_reason", sa.Text, nullable=True),
        sa.Column("confidence", sa.Float, nullable=False, server_default="0.8"),
        sa.Column("generated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_forecasts_shop_week", "forecasts", ["shop_id", "week_start"])

    # ── purchase_orders ────────────────────────────────────────────────────
    op.create_table(
        "purchase_orders",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("shop_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False),
        sa.Column("supplier_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("suppliers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
        sa.Column("total_cost", sa.Float, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('draft','preview_sent','confirmed','sent','cancelled')",
            name="ck_purchase_orders_status",
        ),
    )
    op.create_index("ix_purchase_orders_shop_status", "purchase_orders", ["shop_id", "status"])

    # ── po_line_items ──────────────────────────────────────────────────────
    op.create_table(
        "po_line_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("po_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("purchase_orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sku_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("skus.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("qty", sa.Float, nullable=False),
        sa.Column("unit_price", sa.Float, nullable=False),
        sa.Column("expected_delivery", sa.Date, nullable=True),
    )
    op.create_index("ix_po_line_items_po_id", "po_line_items", ["po_id"])

    # ── alerts ─────────────────────────────────────────────────────────────
    op.create_table(
        "alerts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("shop_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sku_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("skus.id", ondelete="CASCADE"), nullable=False),
        sa.Column("type", sa.String(20), nullable=False),
        sa.Column("triggered_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("resolved", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("message", sa.Text, nullable=True),
        sa.CheckConstraint("type IN ('low_stock','near_expiry','dead_stock')", name="ck_alerts_type"),
    )
    op.create_index("ix_alerts_shop_resolved", "alerts", ["shop_id", "resolved"])

    # Enable Row-Level Security on all tables
    for table in ["shops", "suppliers", "skus", "sales", "forecasts", "purchase_orders", "po_line_items", "alerts"]:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    for table in ["alerts", "po_line_items", "purchase_orders", "forecasts", "sales", "skus", "suppliers", "shops"]:
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
    op.drop_table("alerts")
    op.drop_table("po_line_items")
    op.drop_table("purchase_orders")
    op.drop_table("forecasts")
    op.drop_table("sales")
    op.drop_table("skus")
    op.drop_table("suppliers")
    op.drop_table("shops")
