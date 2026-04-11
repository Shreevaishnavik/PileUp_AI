"""
Celery task: daily alert scan per shop (low stock, near expiry, dead stock).
"""
from __future__ import annotations
import uuid
import sentry_sdk
from datetime import date, timedelta
from tasks import celery_app


@celery_app.task(bind=True, max_retries=3, default_retry_delay=300, name="tasks.run_alert_scan")
def run_alert_scan(self, shop_id: str):
    """
    1. Low stock: current_stock < reorder_point
    2. Near expiry: perishable, last sale > shelf_life * 0.7 days ago
    3. Dead stock: 0 sales in last 30 days
    4. Send WhatsApp notification for new alerts
    5. Auto-resolve alerts where condition no longer applies
    """
    import os
    from sqlalchemy import create_engine, select, func
    from sqlalchemy.orm import sessionmaker

    DATABASE_URL_SYNC = os.getenv("DATABASE_URL", "").replace("+asyncpg", "+psycopg2")

    try:
        engine = create_engine(DATABASE_URL_SYNC)
        SessionLocal = sessionmaker(bind=engine)

        with SessionLocal() as db:
            from models import Shop, SKU, Sale, Alert

            shop = db.execute(
                select(Shop).where(Shop.id == uuid.UUID(shop_id))
            ).scalar_one_or_none()
            if not shop:
                return

            skus = db.execute(select(SKU).where(SKU.shop_id == shop.id)).scalars().all()
            today = date.today()
            thirty_days_ago = today - timedelta(days=30)

            # Existing unresolved alerts (for dedup and auto-resolve)
            existing_alerts = db.execute(
                select(Alert).where(Alert.shop_id == shop.id, Alert.resolved == False)
            ).scalars().all()
            existing_keys = {(str(a.sku_id), a.type) for a in existing_alerts}

            new_alerts = []
            active_conditions = set()

            for sku in skus:
                sku_id_str = str(sku.id)

                # ── Low stock ───────────────────────────────────────────────
                if sku.current_stock < sku.reorder_point:
                    active_conditions.add((sku_id_str, "low_stock"))
                    if (sku_id_str, "low_stock") not in existing_keys:
                        new_alerts.append(Alert(
                            shop_id=shop.id, sku_id=sku.id, type="low_stock",
                            message=f"{sku.name} stock {sku.current_stock}{sku.unit} below reorder point {sku.reorder_point}{sku.unit}",
                        ))

                # ── Near expiry ─────────────────────────────────────────────
                if sku.is_perishable and sku.shelf_life_days:
                    threshold_days = int(sku.shelf_life_days * 0.7)
                    threshold_date = today - timedelta(days=threshold_days)
                    last_sale = db.execute(
                        select(func.max(Sale.sale_date)).where(
                            Sale.shop_id == shop.id, Sale.sku_id == sku.id
                        )
                    ).scalar()
                    if last_sale and last_sale < threshold_date and sku.current_stock > 0:
                        active_conditions.add((sku_id_str, "near_expiry"))
                        if (sku_id_str, "near_expiry") not in existing_keys:
                            new_alerts.append(Alert(
                                shop_id=shop.id, sku_id=sku.id, type="near_expiry",
                                message=f"{sku.name} may expire — consider a discount to clear stock.",
                            ))

                # ── Dead stock ──────────────────────────────────────────────
                recent_sales = db.execute(
                    select(func.sum(Sale.qty_sold)).where(
                        Sale.shop_id == shop.id,
                        Sale.sku_id == sku.id,
                        Sale.sale_date >= thirty_days_ago,
                    )
                ).scalar()
                if (recent_sales is None or recent_sales == 0) and sku.current_stock > 0:
                    active_conditions.add((sku_id_str, "dead_stock"))
                    if (sku_id_str, "dead_stock") not in existing_keys:
                        new_alerts.append(Alert(
                            shop_id=shop.id, sku_id=sku.id, type="dead_stock",
                            message=f"{sku.name} has had no sales in 30 days.",
                        ))

            # Add new alerts
            for alert in new_alerts:
                db.add(alert)

            # Auto-resolve stale alerts
            for alert in existing_alerts:
                key = (str(alert.sku_id), alert.type)
                if key not in active_conditions:
                    alert.resolved = True

            db.commit()

        # Send WhatsApp for new alerts
        import asyncio
        from integrations.whatsapp import send_alert_notification
        for alert in new_alerts:
            try:
                asyncio.run(send_alert_notification(str(shop_id), alert))
            except Exception:
                pass

        return f"Alert scan done for shop {shop_id}: {len(new_alerts)} new alerts"

    except Exception as exc:
        sentry_sdk.capture_exception(exc)
        raise self.retry(exc=exc)
