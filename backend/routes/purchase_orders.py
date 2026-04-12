import uuid
from typing import List
from datetime import date, timedelta
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from database import get_db
from dependencies import get_current_shop
from models import Shop, SKU, Forecast, PurchaseOrder, POLineItem, Supplier
from schemas import PurchaseOrderOut, POLineItemOut

router = APIRouter(tags=["purchase_orders"])


@router.post("/purchase-orders/generate", response_model=List[PurchaseOrderOut], status_code=201)
async def generate_purchase_orders(
    background_tasks: BackgroundTasks,
    current_shop: Shop = Depends(get_current_shop),
    db: AsyncSession = Depends(get_db),
):
    """Generate POs from the latest forecast. Groups line items by supplier."""
    # Load latest forecasts
    fc_result = await db.execute(
        select(Forecast)
        .where(Forecast.shop_id == current_shop.id)
        .order_by(Forecast.generated_at.desc())
    )
    all_forecasts = fc_result.scalars().all()
    if not all_forecasts:
        raise HTTPException(status_code=404, detail="No forecasts found. Run forecast first.")

    week_start = all_forecasts[0].week_start
    forecasts = [f for f in all_forecasts if f.week_start == week_start]

    # Load SKUs
    sku_result = await db.execute(select(SKU).where(SKU.shop_id == current_shop.id))
    skus = {s.id: s for s in sku_result.scalars().all()}

    # Load suppliers
    sup_result = await db.execute(select(Supplier).where(Supplier.shop_id == current_shop.id))
    suppliers = {s.id: s for s in sup_result.scalars().all()}

    # Compute order quantities grouped by supplier
    supplier_lines: dict[uuid.UUID, list] = {}
    skus_without_suppliers = 0
    for fc in forecasts:
        sku = skus.get(fc.sku_id)
        if not sku:
            continue
        if not sku.supplier_id:
            skus_without_suppliers += 1
            continue
        effective_qty = fc.predicted_qty + (fc.claude_adjustment or 0.0)
        order_qty = max(0.0, effective_qty - sku.current_stock)
        if order_qty <= 0:
            continue
        supplier_lines.setdefault(sku.supplier_id, []).append({
            "sku": sku,
            "qty": order_qty,
            "fc": fc,
        })

    if not supplier_lines:
        if skus_without_suppliers > 0:
            raise HTTPException(
                status_code=422,
                detail=f"No purchase orders created: {skus_without_suppliers} SKU(s) have no supplier linked. "
                       f"Go to SKUs page and assign a supplier to each item first.",
            )
        raise HTTPException(
            status_code=422,
            detail="No purchase orders needed: current stock is sufficient for all forecasted demand.",
        )

    # Clean up existing 'draft' POs to prevent duplicate repetition
    from sqlalchemy import delete as sa_delete
    await db.execute(
        sa_delete(POLineItem).where(
            POLineItem.po_id.in_(
                select(PurchaseOrder.id).where(
                    PurchaseOrder.shop_id == current_shop.id,
                    PurchaseOrder.status == "draft"
                )
            )
        )
    )
    await db.execute(
        sa_delete(PurchaseOrder).where(
            PurchaseOrder.shop_id == current_shop.id,
            PurchaseOrder.status == "draft"
        )
    )
    await db.flush()

    created_pos = []
    today = date.today()

    for supplier_id, lines in supplier_lines.items():
        supplier = suppliers.get(supplier_id)
        if not supplier:
            continue
        lead_time = supplier.lead_time_days or 3
        expected_delivery = today + timedelta(days=lead_time)

        total_cost = sum(line["qty"] * line["sku"].unit_price for line in lines)

        po = PurchaseOrder(
            shop_id=current_shop.id,
            supplier_id=supplier_id,
            status="draft",
            total_cost=total_cost,
        )
        db.add(po)
        await db.flush()  # get po.id

        for line in lines:
            item = POLineItem(
                po_id=po.id,
                sku_id=line["sku"].id,
                qty=line["qty"],
                unit_price=line["sku"].unit_price,
                expected_delivery=expected_delivery,
            )
            db.add(item)

        created_pos.append((po, lines, supplier))

    await db.commit()

    # NOTE: Do NOT send WhatsApp here. POs are created as 'draft' for
    # the user to review. Notifications are only sent when confirmed.

    result_pos = []
    for po, lines, supplier in created_pos:
        await db.refresh(po)
        # Load the persisted line items from DB (avoids zip bug)
        li_result = await db.execute(
            select(POLineItem).where(POLineItem.po_id == po.id)
        )
        db_items = li_result.scalars().all()
        # Build sku lookup for names
        sku_lookup = {line["sku"].id: line["sku"] for line in lines}
        li_out = [
            POLineItemOut(
                id=item.id,
                sku_id=item.sku_id,
                sku_name=sku_lookup[item.sku_id].name if item.sku_id in sku_lookup else str(item.sku_id),
                qty=item.qty,
                unit_price=item.unit_price,
                expected_delivery=item.expected_delivery,
                line_total=item.qty * item.unit_price,
            )
            for item in db_items
        ]
        result_pos.append(PurchaseOrderOut(
            id=po.id, shop_id=po.shop_id, supplier_id=po.supplier_id,
            supplier_name=supplier.name, status=po.status,
            total_cost=po.total_cost, created_at=po.created_at,
            sent_at=po.sent_at, confirmed_at=po.confirmed_at,
            line_items=li_out,
        ))

    return result_pos



@router.post("/purchase-orders/{po_id}/send-preview", status_code=202)
async def send_po_preview(
    po_id: uuid.UUID,
    current_shop: Shop = Depends(get_current_shop),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(PurchaseOrder).where(PurchaseOrder.id == po_id, PurchaseOrder.shop_id == current_shop.id)
    )
    po = result.scalar_one_or_none()
    if not po:
        raise HTTPException(status_code=404, detail="Purchase order not found")
    from integrations.whatsapp import send_po_preview
    await send_po_preview(str(po_id))
    po.status = "preview_sent"
    await db.commit()
    return {"message": "Preview sent via WhatsApp"}


@router.post("/purchase-orders/{po_id}/confirm", status_code=200)
async def confirm_po(
    po_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    current_shop: Shop = Depends(get_current_shop),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(PurchaseOrder).where(PurchaseOrder.id == po_id, PurchaseOrder.shop_id == current_shop.id)
    )
    po = result.scalar_one_or_none()
    if not po:
        raise HTTPException(status_code=404, detail="Purchase order not found")
    if po.status in ("sent", "cancelled"):
        raise HTTPException(status_code=400, detail=f"PO is already {po.status}")

    from datetime import datetime, timezone

    # Mark as confirmed immediately
    po.status = "confirmed"
    po.confirmed_at = datetime.now(timezone.utc)
    await db.commit()

    # Send WhatsApp notification to the supplier (non-blocking background task)
    async def notify_and_mark_sent():
        try:
            from integrations.whatsapp import send_order_notification_to_supplier
            delivered = await send_order_notification_to_supplier(str(po_id))

            # Always mark as 'sent' — the PO is confirmed by the owner regardless
            # of whether the WhatsApp notification reached the supplier
            import os
            from sqlalchemy import create_engine, update as sa_update
            from sqlalchemy.orm import sessionmaker
            DATABASE_URL_SYNC = os.getenv("DATABASE_URL", "").replace("+asyncpg", "+psycopg2")
            engine = create_engine(DATABASE_URL_SYNC)
            SyncSession = sessionmaker(bind=engine)
            with SyncSession() as sess:
                sess.execute(
                    sa_update(PurchaseOrder)
                    .where(PurchaseOrder.id == po_id)
                    .values(status="sent", sent_at=datetime.now(timezone.utc))
                )
                sess.commit()

            if delivered:
                print(f"✅ WhatsApp sent for PO {po_id}, status → 'sent'")
            else:
                print(f"⚠️ WhatsApp delivery failed for PO {po_id} (token expired?), status → 'sent' anyway")
        except Exception as e:
            import traceback
            print(f"❌ WhatsApp notification failed for PO {po_id}: {e}")
            traceback.print_exc()

    background_tasks.add_task(notify_and_mark_sent)
    return {"message": "PO confirmed. Supplier will be notified via WhatsApp."}


@router.get("/purchase-orders", response_model=List[PurchaseOrderOut])
async def list_purchase_orders(
    current_shop: Shop = Depends(get_current_shop),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(PurchaseOrder)
        .where(PurchaseOrder.shop_id == current_shop.id)
        .order_by(PurchaseOrder.created_at.desc())
    )
    pos = result.scalars().all()

    sup_result = await db.execute(select(Supplier).where(Supplier.shop_id == current_shop.id))
    suppliers = {s.id: s for s in sup_result.scalars().all()}

    # Load SKU names for line items
    sku_result = await db.execute(select(SKU).where(SKU.shop_id == current_shop.id))
    skus = {s.id: s.name for s in sku_result.scalars().all()}

    out = []
    for po in pos:
        li_result = await db.execute(select(POLineItem).where(POLineItem.po_id == po.id))
        line_items = li_result.scalars().all()
        sup = suppliers.get(po.supplier_id)
        out.append(PurchaseOrderOut(
            id=po.id, shop_id=po.shop_id, supplier_id=po.supplier_id,
            supplier_name=sup.name if sup else None,
            status=po.status, total_cost=po.total_cost,
            created_at=po.created_at, sent_at=po.sent_at, confirmed_at=po.confirmed_at,
            line_items=[
                POLineItemOut(
                    id=li.id, sku_id=li.sku_id,
                    sku_name=skus.get(li.sku_id),
                    qty=li.qty,
                    unit_price=li.unit_price,
                    expected_delivery=li.expected_delivery,
                    line_total=li.qty * li.unit_price,
                )
                for li in line_items
            ],
        ))
    return out
