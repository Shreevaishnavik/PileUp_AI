import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from database import get_db
from dependencies import get_current_shop
from models import Shop, SKU, Alert, Sale, Supplier
from schemas import SKUCreate, SKUUpdate, SKUOut

router = APIRouter(tags=["skus"])


def _alert_status(sku: SKU) -> str:
    if sku.current_stock <= 0:
        return "critical"
    if sku.current_stock < sku.reorder_point:
        return "low"
    return "healthy"


@router.post("/skus", response_model=SKUOut, status_code=201)
async def create_sku(
    payload: SKUCreate,
    current_shop: Shop = Depends(get_current_shop),
    db: AsyncSession = Depends(get_db),
):
    sku = SKU(shop_id=current_shop.id, **payload.model_dump())
    db.add(sku)
    await db.commit()
    await db.refresh(sku)
    out = SKUOut.model_validate(sku)
    out.alert_status = _alert_status(sku)
    return out


@router.get("/skus", response_model=List[SKUOut])
async def list_skus(
    current_shop: Shop = Depends(get_current_shop),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(SKU).where(SKU.shop_id == current_shop.id))
    skus = result.scalars().all()
    out = []
    for sku in skus:
        s = SKUOut.model_validate(sku)
        s.alert_status = _alert_status(sku)
        out.append(s)
    return out


@router.patch("/skus/{sku_id}/stock", response_model=SKUOut)
async def update_stock(
    sku_id: uuid.UUID,
    payload: SKUUpdate,
    current_shop: Shop = Depends(get_current_shop),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(SKU).where(SKU.id == sku_id, SKU.shop_id == current_shop.id)
    )
    sku = result.scalar_one_or_none()
    if not sku:
        raise HTTPException(status_code=404, detail="SKU not found")
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(sku, field, value)
    await db.commit()
    await db.refresh(sku)
    out = SKUOut.model_validate(sku)
    out.alert_status = _alert_status(sku)
    return out


@router.delete("/skus/{sku_id}", status_code=204)
async def delete_sku(
    sku_id: uuid.UUID,
    current_shop: Shop = Depends(get_current_shop),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(SKU).where(SKU.id == sku_id, SKU.shop_id == current_shop.id)
    )
    sku = result.scalar_one_or_none()
    if not sku:
        raise HTTPException(status_code=404, detail="SKU not found")
    await db.delete(sku)
    await db.commit()


@router.post("/skus/auto-reorder")
async def auto_calculate_reorder(
    current_shop: Shop = Depends(get_current_shop),
    db: AsyncSession = Depends(get_db),
):
    """
    Auto-calculate reorder_point for all SKUs using:
        reorder_point = daily_avg_sales × lead_time_days × 1.5 (safety buffer)
    Lead time is taken from the matching supplier (via items_supplied fuzzy match).
    Falls back to 2 days if no supplier found.
    """
    from datetime import date, timedelta

    # ── Get all SKUs for this shop ────────────────────────────────────────
    sku_result = await db.execute(select(SKU).where(SKU.shop_id == current_shop.id))
    skus = sku_result.scalars().all()
    if not skus:
        return {"updated": 0, "message": "No SKUs found"}

    # ── Get all suppliers for lead time lookup ────────────────────────────
    sup_result = await db.execute(select(Supplier).where(Supplier.shop_id == current_shop.id))
    suppliers = sup_result.scalars().all()

    def get_lead_time(sku_name: str) -> int:
        """Find the supplier that carries this SKU and return its lead_time_days."""
        name_lower = sku_name.lower()
        for sup in suppliers:
            items = [i.lower() for i in (sup.items_supplied or [])]
            if any(name_lower in item or item in name_lower for item in items):
                return sup.lead_time_days or 2
        return 2  # default 2 days

    # ── Anchor to max sale_date in DB (handles historical CSV) ───────────
    latest_result = await db.execute(
        select(func.max(Sale.sale_date)).where(Sale.shop_id == current_shop.id)
    )
    latest_date = latest_result.scalar_one_or_none()
    if not latest_date:
        return {"updated": 0, "message": "No sales data found — upload CSV first"}

    cutoff = latest_date - timedelta(days=180)

    # ── Calculate daily avg per SKU and update reorder_point ─────────────
    updated = 0
    for sku in skus:
        sales_result = await db.execute(
            select(func.sum(Sale.qty_sold), func.count(Sale.id))
            .where(
                Sale.shop_id == current_shop.id,
                Sale.sku_id == sku.id,
                Sale.sale_date >= cutoff,
            )
        )
        row = sales_result.one()
        total_qty = float(row[0] or 0)
        num_days = int(row[1] or 1)

        if total_qty == 0:
            continue

        daily_avg = total_qty / max(num_days, 1)
        lead_time = get_lead_time(sku.name)
        reorder = daily_avg * lead_time * 1.5  # 1.5× safety buffer

        # Round to nearest 5 for cleanliness
        reorder_rounded = max(1.0, round(reorder / 5) * 5)
        sku.reorder_point = reorder_rounded
        updated += 1

    await db.commit()
    return {"updated": updated, "message": f"Auto-calculated reorder points for {updated} SKUs"}
