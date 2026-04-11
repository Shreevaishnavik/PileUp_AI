import os
import uuid
from typing import Optional
import httpx
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from database import get_db
from models import Shop

bearer_scheme = HTTPBearer(auto_error=False)

CLERK_SECRET_KEY = os.getenv("CLERK_SECRET_KEY", "")
DEV_MODE = not CLERK_SECRET_KEY.startswith("sk_") or "xxx" in CLERK_SECRET_KEY


async def verify_clerk_token(token: str) -> dict:
    """Verify a Clerk session token and return the claims."""
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            "https://api.clerk.com/v1/sessions/verify",
            headers={
                "Authorization": f"Bearer {CLERK_SECRET_KEY}",
                "Content-Type": "application/json",
            },
            params={"token": token},
        )
    if resp.status_code != 200:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
        )
    return resp.json()


async def get_current_shop(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> Shop:
    """
    FastAPI dependency: validates Clerk JWT (or bypasses in dev mode),
    and returns the associated Shop record.
    """
    if DEV_MODE:
        # Dev mode — explicitly target the primary test shop to prevent data shifting
        result = await db.execute(select(Shop).where(Shop.name == "Dev Shop").limit(1))
        shop = result.scalar_one_or_none()
        
        # Fallback to the first shop or create one if Dev Shop doesn't exist at all
        if not shop:
            result = await db.execute(select(Shop).limit(1))
            shop = result.scalar_one_or_none()

        if not shop:
            shop_id = uuid.uuid4()
            shop = Shop(
                id=shop_id,
                owner_id="dev-user",
                name="Dev Shop",
                city="Mumbai",
                timezone="Asia/Kolkata"
            )
            db.add(shop)
            await db.commit()
            await db.refresh(shop)
            
        return shop

    # Production — require Bearer token
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header required",
        )

    token = credentials.credentials
    claims = await verify_clerk_token(token)

    clerk_user_id: Optional[str] = claims.get("user_id") or claims.get("sub")
    if not clerk_user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing user identity",
        )

    result = await db.execute(
        select(Shop).where(Shop.clerk_user_id == clerk_user_id)
    )
    shop = result.scalar_one_or_none()

    if not shop:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Shop profile not found. Please complete onboarding.",
        )

    return shop
