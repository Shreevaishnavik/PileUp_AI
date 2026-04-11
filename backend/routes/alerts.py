import uuid
from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from database import get_db
from dependencies import get_current_shop
from models import Shop, Alert, SKU
from schemas import AlertOut

router = APIRouter(tags=["alerts"])


@router.get("/alerts", response_model=List[AlertOut])
async def list_alerts(
    resolved: bool = False,
    current_shop: Shop = Depends(get_current_shop),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Alert)
        .where(Alert.shop_id == current_shop.id, Alert.resolved == resolved)
        .order_by(Alert.triggered_at.desc())
    )
    alerts = result.scalars().all()

    sku_result = await db.execute(select(SKU).where(SKU.shop_id == current_shop.id))
    sku_names = {s.id: s.name for s in sku_result.scalars().all()}

    return [
        AlertOut(
            id=a.id, shop_id=a.shop_id, sku_id=a.sku_id,
            sku_name=sku_names.get(a.sku_id),
            type=a.type, triggered_at=a.triggered_at,
            resolved=a.resolved, message=a.message,
        )
        for a in alerts
    ]


@router.post("/alerts/{alert_id}/resolve", status_code=200)
async def resolve_alert(
    alert_id: uuid.UUID,
    current_shop: Shop = Depends(get_current_shop),
    db: AsyncSession = Depends(get_db),
):
    from sqlalchemy import select
    result = await db.execute(
        select(Alert).where(Alert.id == alert_id, Alert.shop_id == current_shop.id)
    )
    alert = result.scalar_one_or_none()
    if not alert:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.resolved = True
    await db.commit()
    return {"message": "Alert resolved"}
