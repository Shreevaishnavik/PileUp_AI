import uuid
import json
import os
from typing import List
from datetime import date
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import redis.asyncio as aioredis

from database import get_db
from dependencies import get_current_shop
from models import Shop, SKU, Forecast
from schemas import ForecastOut, ForecastJobResponse

router = APIRouter(tags=["forecasts"])
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")


async def get_redis():
    r = aioredis.from_url(REDIS_URL, decode_responses=True)
    try:
        yield r
    finally:
        await r.aclose()


# ── Weather endpoint MUST come before /{shop_id}/... routes ──────────────────
# FastAPI matches routes top-to-bottom; placing /weather after /{shop_id}/latest
# would cause "weather" to be parsed as a shop_id UUID (and fail with 422).
@router.get("/weather")
async def get_shop_weather(current_shop: Shop = Depends(get_current_shop)):
    """
    Return 5-day weather forecast for the shop's city.
    Displayed as a weather strip on the Forecast page.
    """
    import asyncio
    from concurrent.futures import ThreadPoolExecutor

    city = current_shop.city or "Chennai"

    def _fetch():
        from ml.weather_fetcher import get_weather
        return get_weather(city)

    loop = asyncio.get_running_loop()
    with ThreadPoolExecutor() as pool:
        weather = await loop.run_in_executor(pool, _fetch)

    return {"city": city, "forecast": weather}


@router.get("/forecasts/{shop_id}/latest", response_model=List[ForecastOut])
async def get_latest_forecasts(
    shop_id: uuid.UUID,
    current_shop: Shop = Depends(get_current_shop),
    db: AsyncSession = Depends(get_db),
):
    if current_shop.id != shop_id:
        raise HTTPException(status_code=403, detail="Access denied")

    today = date.today()
    # Find the most recent week_start
    fc_result = await db.execute(
        select(Forecast)
        .where(Forecast.shop_id == shop_id)
        .order_by(Forecast.generated_at.desc())
        .limit(1)
    )
    latest = fc_result.scalar_one_or_none()

    if not latest:
        # No forecast yet — enqueue
        from tasks.forecast_task import run_shop_forecast
        task = run_shop_forecast.delay(str(shop_id))
        return []

    week_start = latest.week_start
    all_fc_result = await db.execute(
        select(Forecast)
        .where(Forecast.shop_id == shop_id, Forecast.week_start == week_start)
        .order_by(Forecast.generated_at.desc())
    )
    forecasts = all_fc_result.scalars().all()

    # Load SKUs for names and stock
    sku_result = await db.execute(select(SKU).where(SKU.shop_id == shop_id))
    skus = {s.id: s for s in sku_result.scalars().all()}

    # Deduplicate by sku_id — keep only the most recently generated forecast per SKU
    seen_skus: set = set()
    out = []
    for fc in forecasts:
        if fc.sku_id in seen_skus:
            continue
        seen_skus.add(fc.sku_id)

        sku = skus.get(fc.sku_id)
        effective_qty = fc.predicted_qty + (fc.claude_adjustment or 0.0)
        current_stock = sku.current_stock if sku else 0.0
        order_qty = max(0.0, effective_qty - current_stock)
        out.append(ForecastOut(
            id=fc.id, shop_id=fc.shop_id, sku_id=fc.sku_id,
            sku_name=sku.name if sku else None,
            week_start=fc.week_start,
            predicted_qty=fc.predicted_qty,
            lower_bound=fc.lower_bound, upper_bound=fc.upper_bound,
            claude_adjustment=fc.claude_adjustment, claude_reason=fc.claude_reason,
            confidence=fc.confidence, generated_at=fc.generated_at,
            current_stock=current_stock, order_qty=order_qty,
        ))
    return sorted(out, key=lambda f: f.order_qty or 0, reverse=True)


@router.post("/forecasts/{shop_id}/trigger", response_model=ForecastJobResponse, status_code=202)
async def trigger_forecast(
    shop_id: uuid.UUID,
    current_shop: Shop = Depends(get_current_shop),
):
    if current_shop.id != shop_id:
        raise HTTPException(status_code=403, detail="Access denied")
    from tasks.forecast_task import run_shop_forecast
    task = run_shop_forecast.delay(str(shop_id))
    return ForecastJobResponse(job_id=task.id, status="queued", message="Forecast job enqueued")


@router.get("/forecasts/job/{job_id}", response_model=ForecastJobResponse)
async def poll_forecast_job(job_id: str, current_shop: Shop = Depends(get_current_shop)):
    from tasks import celery_app
    result = celery_app.AsyncResult(job_id)
    return ForecastJobResponse(
        job_id=job_id,
        status=result.status,
        message=str(result.result) if result.ready() else "Job is running",
    )
