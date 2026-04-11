"""
Vyapar/Marg POS sync integration.
Pulls 90-day sales data and upserts to the sales table.
"""
from __future__ import annotations
import os
import sentry_sdk
from datetime import date, timedelta


def sync_vyapar(shop_id: str, api_key: str) -> int:
    """
    Pull 90-day sales from Vyapar export API.
    Map to internal sales schema and upsert.
    Returns number of records upserted.
    """
    if not api_key:
        return 0

    import httpx
    import uuid
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import sessionmaker

    DATABASE_URL_SYNC = os.getenv("DATABASE_URL", "").replace("+asyncpg", "+psycopg2")
    engine = create_engine(DATABASE_URL_SYNC)
    SessionLocal = sessionmaker(bind=engine)

    # Pull from Vyapar API (90-day window)
    since = (date.today() - timedelta(days=90)).isoformat()
    try:
        with httpx.Client(timeout=30.0) as client:
            resp = client.get(
                "https://api.vyapar.in/v1/sales",
                params={"since": since, "limit": 5000},
                headers={"X-API-Key": api_key, "Accept": "application/json"},
            )
            if resp.status_code != 200:
                sentry_sdk.capture_message(f"Vyapar API error: {resp.status_code}")
                return 0
            raw_sales = resp.json().get("data", [])
    except Exception as e:
        sentry_sdk.capture_exception(e)
        # If Vyapar unavailable, return 0 without crashing
        return 0

    if not raw_sales:
        return 0

    with SessionLocal() as db:
        from models import SKU, Sale
        from thefuzz import process

        skus = db.execute(
            select(SKU).where(SKU.shop_id == uuid.UUID(shop_id))
        ).scalars().all()
        sku_map = {s.name.lower(): s.id for s in skus}
        sku_names = list(sku_map.keys())

        upserted = 0
        for row in raw_sales:
            try:
                raw_name = str(row.get("item_name", "")).strip().lower()
                qty = float(row.get("quantity", 0) or 0)
                sale_date = date.fromisoformat(row.get("date", date.today().isoformat()))

                if not raw_name or qty <= 0 or not sku_names:
                    continue

                match, score = process.extractOne(raw_name, sku_names)
                if score < 65:
                    continue

                sale = Sale(
                    shop_id=uuid.UUID(shop_id),
                    sku_id=sku_map[match],
                    qty_sold=qty,
                    sale_date=sale_date,
                    source="pos",
                )
                db.merge(sale)
                upserted += 1
            except Exception:
                continue

        db.commit()
    return upserted
