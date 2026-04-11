"""
FastAPI dependency: resolves the current shop from the X-Username header.
"""
import uuid
from typing import Optional
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from database import get_db
from models import Shop


async def get_current_shop(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> Shop:
    """
    Resolve the current shop from the X-Username header.
    """
    username = request.headers.get("X-Username", "").strip().lower()

    if not username:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated. Please login.",
        )

    result = await db.execute(select(Shop).where(Shop.username == username))
    shop = result.scalar_one_or_none()

    if not shop:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Shop profile not found. Please register.",
        )

    return shop
