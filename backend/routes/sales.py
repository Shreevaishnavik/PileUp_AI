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
                new_sku = SKU(
                    shop_id=current_shop.id,
                    name=raw_name,
                    unit=unit,
                    current_stock=0.0,
                    reorder_point=0.0,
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
