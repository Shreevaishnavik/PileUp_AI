"""
Celery task: run full forecast pipeline for a shop.
"""
from __future__ import annotations
try:
    import sentry_sdk
except ImportError:
    class sentry_sdk:  # type: ignore
        @staticmethod
        def capture_exception(e): pass
import pandas as pd
from datetime import date, timedelta
from celery import shared_task
from tasks import celery_app


@celery_app.task(bind=True, max_retries=3, default_retry_delay=300, name="tasks.run_shop_forecast")
def run_shop_forecast(self, shop_id: str):
    """
    1. Load all SKUs for shop
    2. Load up to 3 years of sales history
    3. Fetch weather and festivals
    4. Run Prophet per SKU
    5. Claude adjustment (batch)
    6. Write results to DB + cache in Redis
    7. Trigger PO generation
    """
    import asyncio
    from sqlalchemy import create_engine, select, text
    from sqlalchemy.orm import Session
    import os, json, uuid
    import redis

    DATABASE_URL_SYNC = os.getenv("DATABASE_URL", "").replace("+asyncpg", "+psycopg2")
    REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

    try:
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        engine = create_engine(DATABASE_URL_SYNC)
        SessionLocal = sessionmaker(bind=engine)

        with SessionLocal() as db:
            from models import Shop, SKU, Sale, Forecast

            shop = db.execute(
                select(Shop).where(Shop.id == uuid.UUID(shop_id))
            ).scalar_one_or_none()
            if not shop:
                return f"Shop {shop_id} not found"

            skus = db.execute(select(SKU).where(SKU.shop_id == shop.id)).scalars().all()
            if not skus:
                return "No SKUs"

            # Load sales history (3 years)
            three_years_ago = date.today() - timedelta(days=365 * 3)
            sales = db.execute(
                select(Sale).where(
                    Sale.shop_id == shop.id,
                    Sale.sale_date >= three_years_ago,
                )
            ).scalars().all()

            sales_by_sku: dict[str, list] = {}
            for s in sales:
                key = str(s.sku_id)
                sales_by_sku.setdefault(key, []).append(
                    {"sale_date": s.sale_date, "qty_sold": s.qty_sold}
                )

            # Weather + festivals
            from ml.weather_fetcher import get_weather
            from ml.festival_loader import get_festivals

            weather_list = get_weather(shop.city or "Mumbai")
            weather_df = pd.DataFrame(weather_list) if weather_list else pd.DataFrame()

            week_start = date.today()
            week_end = week_start + timedelta(days=6)
            festivals = get_festivals(shop.city or "", shop.country or "india", week_start, week_end)

            # Run Prophet per SKU
            from ml.prophet_runner import run_forecast

            fc_payloads = []
            for sku in skus:
                sku_sales = sales_by_sku.get(str(sku.id), [])
                sales_df = pd.DataFrame(sku_sales) if sku_sales else pd.DataFrame(columns=["sale_date", "qty_sold"])

                fc = run_forecast(
                    shop_id=shop_id,
                    sku_id=str(sku.id),
                    sales_df=sales_df,
                    weather_df=weather_df,
                    festival_dates=festivals,
                )
                fc["sku_name"] = sku.name
                fc["current_stock"] = sku.current_stock
                fc_payloads.append(fc)

            # Build weather summary for logging (Claude removed — no API key)
            weather_summary = ", ".join(
                f"{w['date']}: {w['temp_max']}°C rain={w['rain_mm']}mm"
                for w in weather_list[:3]
            ) if weather_list else "No data"
            print(f"🌦️  Weather context: {weather_summary}")

            # Map weather/festival adjustments into the claude_adjustment DB fields
            # so the frontend renders the UI deltas natively.
            for fc in fc_payloads:
                fc["claude_adjustment"] = fc.pop("weather_adjustment", 0.0)
                fc["claude_reason"] = fc.pop("weather_reason", "")


            # Write to DB — delete any existing forecasts for this week first
            # to prevent duplicate rows when forecast is re-triggered
            from sqlalchemy import delete as sa_delete
            db.execute(
                sa_delete(Forecast).where(
                    Forecast.shop_id == shop.id,
                    Forecast.week_start == week_start,
                )
            )
            db.flush()

            for fc in fc_payloads:
                forecast_row = Forecast(
                    shop_id=shop.id,
                    sku_id=uuid.UUID(fc["sku_id"]),
                    week_start=fc["week_start"],
                    predicted_qty=fc["predicted_qty"],
                    lower_bound=fc["lower_bound"],
                    upper_bound=fc["upper_bound"],
                    claude_adjustment=fc.get("claude_adjustment", 0.0),
                    claude_reason=fc.get("claude_reason", ""),
                    confidence=fc["confidence"],
                )
                db.add(forecast_row)
            db.commit()

            # Cache in Redis (TTL 7 days)
            try:
                r = redis.from_url(REDIS_URL, decode_responses=True)
                cache_key = f"forecast:{shop_id}:{week_start.isoformat()}"
                r.setex(cache_key, 7 * 86400, json.dumps([
                    {**fc, "week_start": str(fc["week_start"])} for fc in fc_payloads
                ]))
            except Exception:
                pass

            # Notify shop owner that 7-day forecast is ready via WhatsApp
            try:
                from integrations.whatsapp import send_forecast_ready_notification
                asyncio.run(send_forecast_ready_notification(shop_id, fc_payloads))
            except Exception:
                pass  # Non-critical: don't fail forecast if notification fails

        # Reset ALL sent/confirmed POs to draft after new forecast
        # When new data is fed and a new prediction is made, old POs
        # should revert to draft so the shop owner can review again
        try:
            with SessionLocal() as db:
                from sqlalchemy import update as sa_update
                from models import PurchaseOrder
                db.execute(
                    sa_update(PurchaseOrder)
                    .where(
                        PurchaseOrder.shop_id == uuid.UUID(shop_id),
                        PurchaseOrder.status.in_(["sent", "confirmed"]),
                    )
                    .values(
                        status="draft",
                        sent_at=None,
                        confirmed_at=None,
                    )
                )
                db.commit()
        except Exception:
            pass

        # Trigger PO generation
        from tasks.po_task import generate_purchase_order
        generate_purchase_order.delay(shop_id)

        return f"Forecast complete for shop {shop_id}, {len(fc_payloads)} SKUs"

    except Exception as exc:
        sentry_sdk.capture_exception(exc)
        raise self.retry(exc=exc)


@celery_app.task(bind=True, max_retries=3, default_retry_delay=60, name="tasks.sync_pos_task")
def sync_pos_task(self, shop_id: str, api_key: str):
    """Pull 90-day sales from Vyapar/Marg POS and upsert to DB."""
    try:
        from integrations.pos_sync import sync_vyapar
        sync_vyapar(shop_id, api_key)
        return "POS sync complete"
    except Exception as exc:
        sentry_sdk.capture_exception(exc)
        raise self.retry(exc=exc)


@celery_app.task(bind=True, max_retries=2, name="tasks.process_whatsapp_image")
def process_whatsapp_image(self, media_id: str, phone: str):
    """Download WhatsApp image by media_id and trigger OCR pipeline."""
    import os, httpx
    try:
        from dotenv import load_dotenv
        load_dotenv(override=True)
        token = os.getenv("META_WHATSAPP_TOKEN", "")
        phone_id = os.getenv("META_PHONE_NUMBER_ID", "")
        url = f"https://graph.facebook.com/v19.0/{media_id}"
        headers = {"Authorization": f"Bearer {token}"}
        resp = httpx.get(url, headers=headers, timeout=10)
        media_url = resp.json().get("url", "")
        if not media_url:
            return
        img_resp = httpx.get(media_url, headers=headers, timeout=30)
        image_bytes = img_resp.content
        # OCR
        import asyncio
        from integrations.ocr import extract_ledger
        asyncio.run(extract_ledger(image_bytes))
    except Exception as exc:
        sentry_sdk.capture_exception(exc)
        raise self.retry(exc=exc)
