"""Authentication routes: register and login with username/password."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import bcrypt

from database import get_db
from models import Shop, Supplier
from schemas import UserRegister, UserLogin, ShopOut

router = APIRouter(tags=["auth"])

# ── Default suppliers (seeded for every new user) ─────────────────────────────
DEFAULT_SUPPLIERS = [
    {
        "name": "Annapoorna Wholesale Traders",
        "whatsapp_number": "+919876500001",
        "email": "orders@annapoorna.in",
        "items_supplied": ["rice", "dal", "sugar", "atta", "basmati", "ghee"],
        "lead_time_days": 2,
    },
    {
        "name": "HUL Authorized Distributor",
        "whatsapp_number": "+919876500002",
        "email": "hul.dist@gmail.com",
        "items_supplied": ["Surf Excel", "Red Label tea", "Horlicks"],
        "lead_time_days": 3,
    },
    {
        "name": "Parle Products Distributor",
        "whatsapp_number": "+919876500003",
        "email": "parle.dist@gmail.com",
        "items_supplied": ["Parle-G"],
        "lead_time_days": 3,
    },
    {
        "name": "Nestle India Distributor",
        "whatsapp_number": "+919876500004",
        "email": "nestle.dist@gmail.com",
        "items_supplied": ["Maggi"],
        "lead_time_days": 4,
    },
    {
        "name": "ITC Foods Distributor",
        "whatsapp_number": "+919876500005",
        "email": "itc.foods@gmail.com",
        "items_supplied": ["Aashirvaad atta"],
        "lead_time_days": 3,
    },
    {
        "name": "Amul (GCMMF) Distributor",
        "whatsapp_number": "+919876500006",
        "email": "amul.dist@gmail.com",
        "items_supplied": ["Amul butter"],
        "lead_time_days": 2,
    },
    {
        "name": "Coca-Cola India Distributor",
        "whatsapp_number": "+919876500007",
        "email": "cocacola.dist@gmail.com",
        "items_supplied": ["Maaza", "oil", "coconut oil"],
        "lead_time_days": 3,
    },
    {
        "name": "Daily Fresh Bakery & Farms",
        "whatsapp_number": "+919876500008",
        "email": "dailyfresh@gmail.com",
        "items_supplied": ["bread", "eggs"],
        "lead_time_days": 1,
    },
    {
        "name": "Spice Farm Traders",
        "whatsapp_number": "+919876500009",
        "email": "spicefarm@gmail.com",
        "items_supplied": ["turmeric", "chilli powder"],
        "lead_time_days": 2,
    },
]


def hash_password(password: str) -> str:
    """Hash a password using bcrypt."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    """Verify a password against a bcrypt hash."""
    return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))


@router.post("/auth/register", response_model=ShopOut, status_code=201)
async def register(payload: UserRegister, db: AsyncSession = Depends(get_db)):
    """Register a new user with username + password. Creates a shop profile
    and seeds default suppliers."""
    username = payload.username.strip().lower()
    if not username or len(username) < 3:
        raise HTTPException(status_code=400, detail="Username must be at least 3 characters")
    if not payload.password or len(payload.password) < 4:
        raise HTTPException(status_code=400, detail="Password must be at least 4 characters")

    # Check if username already taken
    existing = await db.execute(select(Shop).where(Shop.username == username))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Username already taken")

    shop = Shop(
        username=username,
        password_hash=hash_password(payload.password),
        name="My Shop",
    )
    db.add(shop)
    await db.flush()  # get shop.id before creating suppliers

    # Seed default suppliers for this new shop
    for sup_data in DEFAULT_SUPPLIERS:
        supplier = Supplier(
            shop_id=shop.id,
            name=sup_data["name"],
            whatsapp_number=sup_data.get("whatsapp_number"),
            email=sup_data.get("email"),
            items_supplied=sup_data.get("items_supplied", []),
            lead_time_days=sup_data.get("lead_time_days", 3),
        )
        db.add(supplier)

    await db.commit()
    await db.refresh(shop)
    return shop


@router.post("/auth/login", response_model=ShopOut)
async def login(payload: UserLogin, db: AsyncSession = Depends(get_db)):
    """Login with username + password. Returns the shop profile."""
    username = payload.username.strip().lower()

    result = await db.execute(select(Shop).where(Shop.username == username))
    shop = result.scalar_one_or_none()

    if not shop or not verify_password(payload.password, shop.password_hash):
        raise HTTPException(
            status_code=401,
            detail="Invalid username or password"
        )

    return shop
