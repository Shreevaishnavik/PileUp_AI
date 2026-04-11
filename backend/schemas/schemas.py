from __future__ import annotations
import uuid
from datetime import date, datetime
from typing import Optional, List
from pydantic import BaseModel, Field, validator

# ─── Auth ──────────────────────────────────────────────────────────────────────
class UserRegister(BaseModel):
    username: str
    password: str

class UserLogin(BaseModel):
    username: str
    password: str


# ─── Shop ─────────────────────────────────────────────────────────────────────
class ShopCreate(BaseModel):
    name: str = "My Shop"
    owner_phone: Optional[str] = None
    city: Optional[str] = None
    country: str = "india"
    timezone: str = "Asia/Kolkata"
    language: str = "en"


class ShopUpdate(BaseModel):
    name: Optional[str] = None
    owner_phone: Optional[str] = None
    city: Optional[str] = None
    timezone: Optional[str] = None
    language: Optional[str] = None


class ShopOut(BaseModel):
    id: uuid.UUID
    username: str
    owner_phone: Optional[str]
    name: str
    city: Optional[str]
    country: str
    timezone: str
    language: str
    created_at: datetime

    class Config:
        from_attributes = True


# ─── Supplier ─────────────────────────────────────────────────────────────────
class SupplierCreate(BaseModel):
    name: str
    whatsapp_number: Optional[str] = None
    email: Optional[str] = None
    items_supplied: Optional[List[str]] = []
    lead_time_days: int = 3


class SupplierOut(BaseModel):
    id: uuid.UUID
    shop_id: uuid.UUID
    name: str
    whatsapp_number: Optional[str]
    email: Optional[str]
    items_supplied: Optional[List[str]]
    lead_time_days: int

    class Config:
        from_attributes = True


# ─── SKU ──────────────────────────────────────────────────────────────────────
class SKUCreate(BaseModel):
    name: str
    unit: str = "piece"
    current_stock: float = 0.0
    reorder_point: float = 0.0
    supplier_id: Optional[uuid.UUID] = None
    is_perishable: bool = False
    shelf_life_days: Optional[int] = None
    unit_price: float = 0.0  # stored in paise


class SKUUpdate(BaseModel):
    current_stock: Optional[float] = None
    reorder_point: Optional[float] = None
    supplier_id: Optional[uuid.UUID] = None
    unit_price: Optional[float] = None


class SKUOut(BaseModel):
    id: uuid.UUID
    shop_id: uuid.UUID
    name: str
    unit: str
    current_stock: float
    reorder_point: float
    supplier_id: Optional[uuid.UUID]
    is_perishable: bool
    shelf_life_days: Optional[int]
    unit_price: float
    alert_status: Optional[str] = None  # injected at runtime

    class Config:
        from_attributes = True


# ─── Sale ─────────────────────────────────────────────────────────────────────
class SaleCreate(BaseModel):
    sku_id: uuid.UUID
    qty_sold: float
    sale_date: date
    source: str = "manual"


class SaleOut(BaseModel):
    id: uuid.UUID
    shop_id: uuid.UUID
    sku_id: uuid.UUID
    qty_sold: float
    sale_date: date
    source: str

    class Config:
        from_attributes = True


class CSVUploadResult(BaseModel):
    inserted: int
    errors: List[dict]


# ─── Forecast ─────────────────────────────────────────────────────────────────
class ForecastOut(BaseModel):
    id: uuid.UUID
    shop_id: uuid.UUID
    sku_id: uuid.UUID
    sku_name: Optional[str] = None
    week_start: date
    predicted_qty: float
    lower_bound: float
    upper_bound: float
    claude_adjustment: Optional[float]
    claude_reason: Optional[str]
    confidence: float
    generated_at: datetime
    current_stock: Optional[float] = None
    order_qty: Optional[float] = None  # computed: max(0, predicted - current_stock)

    class Config:
        from_attributes = True


class ForecastJobResponse(BaseModel):
    job_id: str
    status: str
    message: str


# ─── Purchase Orders ──────────────────────────────────────────────────────────
class POLineItemOut(BaseModel):
    id: uuid.UUID
    sku_id: uuid.UUID
    sku_name: Optional[str] = None
    qty: float
    unit_price: float
    expected_delivery: Optional[date]
    line_total: Optional[float] = None  # qty * unit_price / 100 in ₹

    class Config:
        from_attributes = True


class PurchaseOrderOut(BaseModel):
    id: uuid.UUID
    shop_id: uuid.UUID
    supplier_id: uuid.UUID
    supplier_name: Optional[str] = None
    status: str
    total_cost: float
    created_at: datetime
    sent_at: Optional[datetime]
    confirmed_at: Optional[datetime]
    line_items: List[POLineItemOut] = []

    class Config:
        from_attributes = True


# ─── Alert ────────────────────────────────────────────────────────────────────
class AlertOut(BaseModel):
    id: uuid.UUID
    shop_id: uuid.UUID
    sku_id: uuid.UUID
    sku_name: Optional[str] = None
    type: str
    triggered_at: datetime
    resolved: bool
    message: Optional[str]

    class Config:
        from_attributes = True


# ─── Dashboard ────────────────────────────────────────────────────────────────
class DemandSpikePoint(BaseModel):
    date: date
    sku_name: str
    predicted_qty: float


class FastMover(BaseModel):
    sku_id: uuid.UUID
    sku_name: str
    weekly_velocity: float


class DashboardOut(BaseModel):
    demand_spike_timeline: List[DemandSpikePoint]
    top_10_fast_movers: List[FastMover]
    active_alerts: List[AlertOut]


# ─── OCR ──────────────────────────────────────────────────────────────────────
class OCRRecord(BaseModel):
    sku_name: str
    qty_sold: float
    sale_date: date


class OCRExtractOut(BaseModel):
    raw_text: str
    records: List[OCRRecord]


class OCRConfirmIn(BaseModel):
    records: List[OCRRecord]


# ─── WhatsApp Webhook ─────────────────────────────────────────────────────────
class WhatsAppVerification(BaseModel):
    hub_mode: str
    hub_verify_token: str
    hub_challenge: str
