"""
Celery task: generate purchase orders from latest forecasts.
"""
from __future__ import annotations
import uuid
import sentry_sdk
from datetime import date, timedelta
from tasks import celery_app


@celery_app.task(bind=True, max_retries=3, default_retry_delay=300, name="tasks.generate_purchase_order")
def generate_purchase_order(self, shop_id: str):
    """
    1. Load latest forecasts for shop
    2. Compute order_qty = max(0, predicted_qty + claude_adjustment - current_stock)
    3. Group by supplier_id
    4. Create PurchaseOrder + POLineItem records
    5. Send WhatsApp preview to owner
    """
    import os
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import sessionmaker

    DATABASE_URL_SYNC = os.getenv("DATABASE_URL", "").replace("+asyncpg", "+psycopg2")

    try:
        engine = create_engine(DATABASE_URL_SYNC)
        SessionLocal = sessionmaker(bind=engine)

        with SessionLocal() as db:
            from models import Shop, SKU, Forecast, Supplier, PurchaseOrder, POLineItem

            shop = db.execute(
                select(Shop).where(Shop.id == uuid.UUID(shop_id))
            ).scalar_one_or_none()
            if not shop:
                return

            all_forecasts = db.execute(
                select(Forecast)
                .where(Forecast.shop_id == shop.id)
                .order_by(Forecast.generated_at.desc())
            ).scalars().all()

            if not all_forecasts:
                return "No forecasts"

            week_start = all_forecasts[0].week_start
            forecasts = [f for f in all_forecasts if f.week_start == week_start]

            skus = {s.id: s for s in db.execute(
                select(SKU).where(SKU.shop_id == shop.id)
            ).scalars().all()}

            suppliers = {s.id: s for s in db.execute(
                select(Supplier).where(Supplier.shop_id == shop.id)
            ).scalars().all()}

            # Group lines by supplier
            supplier_lines: dict[uuid.UUID, list] = {}
            for fc in forecasts:
                sku = skus.get(fc.sku_id)
                if not sku or not sku.supplier_id:
                    continue
                effective_qty = fc.predicted_qty + (fc.claude_adjustment or 0.0)
                order_qty = max(0.0, effective_qty - sku.current_stock)
                if order_qty <= 0:
                    continue
                supplier_lines.setdefault(sku.supplier_id, []).append((sku, order_qty))

            today = date.today()
            created_po_ids = []

            for supplier_id, lines in supplier_lines.items():
                supplier = suppliers.get(supplier_id)
                if not supplier:
                    continue
                lead_days = supplier.lead_time_days or 3
                expected_delivery = today + timedelta(days=lead_days)
                total_cost = sum(qty * sku.unit_price for sku, qty in lines)

                po = PurchaseOrder(
                    shop_id=shop.id,
                    supplier_id=supplier_id,
                    status="draft",
                    total_cost=total_cost,
                )
                db.add(po)
                db.flush()

                for sku, qty in lines:
                    db.add(POLineItem(
                        po_id=po.id,
                        sku_id=sku.id,
                        qty=qty,
                        unit_price=sku.unit_price,
                        expected_delivery=expected_delivery,
                    ))
                created_po_ids.append(str(po.id))

            db.commit()

        # Send WhatsApp preview for each PO
        import asyncio
        from integrations.whatsapp import send_po_preview
        for po_id in created_po_ids:
            asyncio.run(send_po_preview(po_id))

        # Notify each supplier about their new PO via WhatsApp
        from integrations.whatsapp import send_order_notification_to_supplier
        for po_id in created_po_ids:
            try:
                asyncio.run(send_order_notification_to_supplier(po_id))
            except Exception:
                pass  # Non-critical: don't fail PO generation if notification fails

        return f"Generated {len(created_po_ids)} POs for shop {shop_id}"

    except Exception as exc:
        sentry_sdk.capture_exception(exc)
        raise self.retry(exc=exc)
