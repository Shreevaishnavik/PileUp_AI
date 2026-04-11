import io
import uuid
from typing import List
from datetime import date
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import pandas as pd
from thefuzz import process

from database import get_db
from dependencies import get_current_shop
from models import Shop, SKU, Sale
from schemas import SaleCreate, SaleOut, CSVUploadResult

router = APIRouter(tags=["sales"])

# Default unit prices (₹) for common kirana items sourced from demo CSV
# Used when auto-creating SKUs so POs show realistic costs instead of ₹0
ITEM_PRICES = {
    "rice": 55.0,
    "basmati": 90.0,
    "dal": 110.0,
    "atta": 50.0,
    "aashirvaad atta": 65.0,
    "sugar": 42.0,
    "oil": 130.0,
    "coconut oil": 170.0,
    "ghee": 480.0,
    "amul butter": 55.0,
    "bread": 35.0,
    "eggs": 7.0,
    "maggi": 14.0,
    "parle-g": 10.0,
    "surf excel": 110.0,
    "red label tea": 250.0,
    "horlicks": 230.0,
    "maaza": 20.0,
    "turmeric": 80.0,
    "chilli powder": 90.0,
}

def _default_price(sku_name: str) -> float:
    """Return a default unit price for a SKU based on name fuzzy match."""
    name_lower = sku_name.lower().strip()
    # Exact match first
    if name_lower in ITEM_PRICES:
        return ITEM_PRICES[name_lower]
    # Substring match
    for key, price in ITEM_PRICES.items():
        if key in name_lower or name_lower in key:
            return price
    return 50.0  # default ₹50 for unknown items



@router.post("/sales/upload", response_model=CSVUploadResult)
async def upload_sales_csv(
    file: UploadFile = File(...),
    current_shop: Shop = Depends(get_current_shop),
    db: AsyncSession = Depends(get_db),
):
    """Parse a CSV with columns [sku_name, qty_sold, sale_date] and ingest into sales table.
    Auto-creates missing SKUs so first-time onboarding works without pre-populating inventory.
    """
    content = await file.read()
    try:
        df = pd.read_csv(io.BytesIO(content))
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"CSV parse error: {e}")

    required_cols = {"sku_name", "qty_sold", "sale_date"}
    missing = required_cols - set(df.columns.str.strip().str.lower())
    if missing:
        raise HTTPException(status_code=422, detail=f"Missing columns: {missing}")

    df.columns = df.columns.str.strip().str.lower()

    # Load existing SKUs for fuzzy matching
    sku_result = await db.execute(select(SKU).where(SKU.shop_id == current_shop.id))
    skus = sku_result.scalars().all()
    sku_map = {s.name.lower(): s.id for s in skus}

    # Load suppliers so we can auto-link new SKUs
    from models import Supplier
    sup_result = await db.execute(select(Supplier).where(Supplier.shop_id == current_shop.id))
    suppliers = sup_result.scalars().all()

    def find_supplier_id(sku_name: str):
        """Return supplier UUID whose items_supplied fuzzy-matches sku_name."""
        name_lower = sku_name.lower()
        for sup in suppliers:
            items = [i.lower() for i in (sup.items_supplied or [])]
            if any(name_lower == item or name_lower in item or item in name_lower for item in items):
                return sup.id
        # fallback: try fuzzy match across all items
        all_items = []
        item_to_sup = {}
        for sup in suppliers:
            for item in (sup.items_supplied or []):
                all_items.append(item.lower())
                item_to_sup[item.lower()] = sup.id
        if all_items:
            match, score = process.extractOne(name_lower, all_items)
            if score >= 75:
                return item_to_sup[match]
        return None

    inserted = 0
    errors = []

    for idx, row in df.iterrows():
        try:
            raw_name = str(row["sku_name"]).strip()
            raw_name_lower = raw_name.lower()
            qty = float(row["qty_sold"])
            sale_date_raw = str(row["sale_date"]).strip()
            sale_date = date.fromisoformat(sale_date_raw)
            unit = str(row["unit"]).strip() if "unit" in df.columns and str(row["unit"]) != "nan" else "piece"

            # Fuzzy match existing SKUs (threshold 80 to avoid false matches)
            sku_id = None
            if sku_map:
                match, score = process.extractOne(raw_name_lower, list(sku_map.keys()))
                if score >= 80:
                    sku_id = sku_map[match]

            # Auto-create SKU if no good match found (first-time onboarding)
            if sku_id is None:
                supplier_id = find_supplier_id(raw_name)
                new_sku = SKU(
                    shop_id=current_shop.id,
                    name=raw_name,
                    unit=unit,
                    current_stock=0.0,
                    reorder_point=0.0,
                    supplier_id=supplier_id,     # auto-linked!
                    unit_price=_default_price(raw_name),  # realistic default price
                )
                db.add(new_sku)
                await db.flush()  # get the new ID
                sku_id = new_sku.id
                sku_map[raw_name_lower] = sku_id  # cache so later rows reuse it

            sale = Sale(shop_id=current_shop.id, sku_id=sku_id, qty_sold=qty, sale_date=sale_date, source="csv")
            db.add(sale)
            inserted += 1
        except Exception as e:
            errors.append({"row": idx + 2, "error": str(e)})

    await db.commit()
    return CSVUploadResult(inserted=inserted, errors=errors)



@router.post("/sales/pos-sync", status_code=202)
async def trigger_pos_sync(
    background_tasks: BackgroundTasks,
    current_shop: Shop = Depends(get_current_shop),
):
    """Enqueue a Celery task to pull 90-day sales from Vyapar/Marg POS."""
    from tasks.forecast_task import sync_pos_task
    task = sync_pos_task.delay(str(current_shop.id), current_shop.pos_api_key or "")
    return {"job_id": task.id, "status": "queued", "message": "POS sync started"}


@router.get("/sales", response_model=List[SaleOut])
async def list_sales(
    sku_id: uuid.UUID | None = None,
    limit: int = 200,
    current_shop: Shop = Depends(get_current_shop),
    db: AsyncSession = Depends(get_db),
):
    q = select(Sale).where(Sale.shop_id == current_shop.id)
    if sku_id:
        q = q.where(Sale.sku_id == sku_id)
    q = q.order_by(Sale.sale_date.desc()).limit(limit)
    result = await db.execute(q)
    return result.scalars().all()
