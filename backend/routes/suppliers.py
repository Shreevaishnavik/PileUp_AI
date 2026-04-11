import uuid
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete as sa_delete

from database import get_db
from dependencies import get_current_shop
from models import Shop, Supplier, SKU, PurchaseOrder, POLineItem
from schemas import SupplierCreate, SupplierOut

router = APIRouter(tags=["suppliers"])


@router.post("/suppliers", response_model=SupplierOut, status_code=201)
async def create_supplier(
    payload: SupplierCreate,
    current_shop: Shop = Depends(get_current_shop),
    db: AsyncSession = Depends(get_db),
):
    supplier = Supplier(shop_id=current_shop.id, **payload.model_dump())
    db.add(supplier)
    await db.commit()
    await db.refresh(supplier)

    # Auto-link SKUs that match items_supplied
    if payload.items_supplied:
        from sqlalchemy import update, func
        for item in payload.items_supplied:
            if not item.strip():
                continue
            await db.execute(
                update(SKU)
                .where(
                    SKU.shop_id == current_shop.id,
                    func.lower(SKU.name).contains(item.strip().lower())
                )
                .values(supplier_id=supplier.id)
            )
        await db.commit()

    return supplier


@router.get("/suppliers", response_model=List[SupplierOut])
async def list_suppliers(
    current_shop: Shop = Depends(get_current_shop),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Supplier).where(Supplier.shop_id == current_shop.id))
    return result.scalars().all()


@router.delete("/suppliers/{supplier_id}", status_code=204)
async def delete_supplier(
    supplier_id: uuid.UUID,
    current_shop: Shop = Depends(get_current_shop),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Supplier).where(Supplier.id == supplier_id, Supplier.shop_id == current_shop.id)
    )
    supplier = result.scalar_one_or_none()
    if not supplier:
        raise HTTPException(status_code=404, detail="Supplier not found")

    # 1. Delete all line items for this supplier's POs (po_line_items.po_id → purchase_orders CASCADE)
    po_ids_result = await db.execute(
        select(PurchaseOrder.id).where(
            PurchaseOrder.supplier_id == supplier_id,
            PurchaseOrder.shop_id == current_shop.id,
        )
    )
    po_ids = [row[0] for row in po_ids_result.fetchall()]
    if po_ids:
        await db.execute(sa_delete(POLineItem).where(POLineItem.po_id.in_(po_ids)))
        await db.execute(
            sa_delete(PurchaseOrder).where(PurchaseOrder.id.in_(po_ids))
        )

    # 2. Delete the supplier (DB CASCADE handles SKU supplier_id → SET NULL automatically)
    await db.delete(supplier)
    await db.commit()
