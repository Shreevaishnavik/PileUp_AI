import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_

from database import get_db
from dependencies import get_current_shop
from models import Shop, SKU, Alert, Forecast, Sale
from schemas import ShopCreate, ShopUpdate, ShopOut, DashboardOut

router = APIRouter(tags=["shops"])


@router.post("/shops", response_model=ShopOut, status_code=201)
async def create_shop(payload: ShopCreate, db: AsyncSession = Depends(get_db)):
    """Create a new shop profile (called during onboarding before Clerk auth exists)."""
    existing = await db.execute(select(Shop).where(Shop.owner_phone == payload.owner_phone))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Phone number already registered")

    shop = Shop(**payload.model_dump())
    db.add(shop)
    await db.commit()
    await db.refresh(shop)
    return shop


@router.get("/shops/me", response_model=ShopOut)
async def get_my_shop(current_shop: Shop = Depends(get_current_shop)):
    """Return the current authenticated shop (dev mode returns the first shop)."""
    return current_shop



@router.patch("/shops/{shop_id}", response_model=ShopOut)
async def update_shop(
    shop_id: uuid.UUID,
    payload: ShopUpdate,
    current_shop: Shop = Depends(get_current_shop),
    db: AsyncSession = Depends(get_db),
):
    if current_shop.id != shop_id:
        raise HTTPException(status_code=403, detail="Access denied")
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(current_shop, field, value)
    await db.commit()
    await db.refresh(current_shop)
    return current_shop


@router.get("/shops/{shop_id}/dashboard", response_model=DashboardOut)
async def get_dashboard(
    shop_id: uuid.UUID,
    current_shop: Shop = Depends(get_current_shop),
    db: AsyncSession = Depends(get_db),
):
    if current_shop.id != shop_id:
        raise HTTPException(status_code=403, detail="Access denied")

    from datetime import date, timedelta, datetime, timezone

    # ── Load SKUs (used for names in timeline, fast movers, waste, alerts) ─
    skus_result = await db.execute(select(SKU).where(SKU.shop_id == shop_id))
    skus = skus_result.scalars().all()

    # ── Demand spike timeline (next 7 days, top 5 SKUs by predicted qty) ─
    today = date.today()
    week_end = today + timedelta(days=7)
    fc_result = await db.execute(
        select(Forecast)
        .where(Forecast.shop_id == shop_id, Forecast.week_start >= today)
        .order_by(Forecast.predicted_qty.desc())
        .limit(35)
    )
    forecasts = fc_result.scalars().all()
    sku_names = {s.id: s.name for s in skus}
    timeline = []
    seen_days: set = set()
    for fc in forecasts:
        key = (fc.week_start, fc.sku_id)
        if key not in seen_days and fc.week_start <= week_end:
            seen_days.add(key)
            timeline.append({
                "date": fc.week_start,
                "sku_name": sku_names.get(fc.sku_id, str(fc.sku_id)),
                "predicted_qty": fc.predicted_qty,
            })

    # ── Top 10 fast movers (last 180 days anchored to most recent sale) ──────
    # Anchoring to max(sale_date) ensures historical CSV data always shows results
    latest_sale_result = await db.execute(
        select(func.max(Sale.sale_date)).where(Sale.shop_id == shop_id)
    )
    latest_sale_date = latest_sale_result.scalar_one_or_none() or today
    cutoff = latest_sale_date - timedelta(days=180)
    sales_result = await db.execute(
        select(Sale.sku_id, func.sum(Sale.qty_sold).label("total"))
        .where(Sale.shop_id == shop_id, Sale.sale_date >= cutoff)
        .group_by(Sale.sku_id)
        .order_by(func.sum(Sale.qty_sold).desc())
        .limit(10)
    )
    fast_movers = [
        {"sku_id": row.sku_id, "sku_name": sku_names.get(row.sku_id, str(row.sku_id)), "weekly_velocity": round(row.total / 26, 2)}
        for row in sales_result.all()
    ]

    # ── Waste cost this month (near_expiry + dead_stock alerts cost) ──────
    month_start = today.replace(day=1)
    alerts_result = await db.execute(
        select(Alert)
        .where(
            Alert.shop_id == shop_id,
            Alert.resolved == False,
            Alert.type.in_(["near_expiry", "dead_stock"]),
        )
    )
    waste_alerts = alerts_result.scalars().all()
    waste_cost = sum(
        next((s.current_stock * s.unit_price for s in skus if s.id == a.sku_id), 0.0)
        for a in waste_alerts
    )

    # ── Active alerts ─────────────────────────────────────────────────────
    active_alerts_result = await db.execute(
        select(Alert).where(Alert.shop_id == shop_id, Alert.resolved == False).limit(20)
    )
    active_alerts = active_alerts_result.scalars().all()
    
    from schemas import AlertOut, DemandSpikePoint, FastMover
    alerts_out = [
        AlertOut(
            id=a.id, shop_id=a.shop_id, sku_id=a.sku_id,
            sku_name=sku_names.get(a.sku_id),
            type=a.type, triggered_at=a.triggered_at,
            resolved=a.resolved, message=a.message
        )
        for a in active_alerts
    ]

    return DashboardOut(
        demand_spike_timeline=[
            DemandSpikePoint(date=t["date"], sku_name=t["sku_name"], predicted_qty=t["predicted_qty"])
            for t in timeline[:7]
        ],
        top_10_fast_movers=[
            FastMover(sku_id=fm["sku_id"], sku_name=fm["sku_name"], weekly_velocity=fm["weekly_velocity"])
            for fm in fast_movers
        ],
        waste_cost_this_month=waste_cost,
        active_alerts=alerts_out,
    )

