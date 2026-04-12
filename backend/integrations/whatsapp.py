"""
WhatsApp Cloud API integration — PO preview, confirmation, and alert notifications.
"""
from __future__ import annotations
import os
import asyncio
import httpx
import sentry_sdk
from typing import Any


def _get_wa_config() -> tuple[str, str]:
    """Read token + phone ID fresh each call from .env so updates take effect."""
    from dotenv import load_dotenv
    load_dotenv(override=True)
    token = os.getenv("META_WHATSAPP_TOKEN", "")
    phone_id = os.getenv("META_PHONE_NUMBER_ID", "")
    return token, phone_id


async def _send_wa_message(payload: dict) -> bool:
    """Send a WhatsApp Cloud API message. Returns True on success."""
    token, phone_id = _get_wa_config()

    # Meta API expects phone numbers without leading '+'
    if "to" in payload and isinstance(payload["to"], str):
        payload["to"] = payload["to"].lstrip("+")

    if not token:
        print(f"\n{'='*50}\n🟢 [DEV MODE] MOCKED WHATSAPP SENT")
        print(f"📲 To Supplier WhatsApp: {payload.get('to')}")
        if 'interactive' in payload:
            text = payload['interactive'].get('body', {}).get('text', '')
            print(f"\n{text}")
            print(f"\n[Buttons]: {[b['reply']['title'] for b in payload['interactive']['action']['buttons']]}")
        elif 'text' in payload:
            print(f"\n{payload['text'].get('body', '')}")
        print(f"{'='*50}\n", flush=True)
        return True

    api_url = f"https://graph.facebook.com/v19.0/{phone_id}/messages"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(api_url, json=payload, headers=headers)
            if resp.status_code != 200:
                print(f"WhatsApp API Error: {resp.text}")
            return resp.status_code == 200
    except Exception as e:
        sentry_sdk.capture_exception(e)
        return False


async def send_po_preview(po_id: str) -> None:
    """
    Send WhatsApp interactive message to shop owner:
    PO summary + Confirm / Edit quick-reply buttons.
    Falls back to SendGrid on failure.
    """
    import os
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import sessionmaker

    DATABASE_URL_SYNC = os.getenv("DATABASE_URL", "").replace("+asyncpg", "+psycopg2")
    engine = create_engine(DATABASE_URL_SYNC)
    SessionLocal = sessionmaker(bind=engine)

    with SessionLocal() as db:
        import uuid
        from models import PurchaseOrder, POLineItem, SKU, Shop, Supplier

        po = db.execute(select(PurchaseOrder).where(PurchaseOrder.id == uuid.UUID(po_id))).scalar_one_or_none()
        if not po:
            return

        shop = db.execute(select(Shop).where(Shop.id == po.shop_id)).scalar_one_or_none()
        supplier = db.execute(select(Supplier).where(Supplier.id == po.supplier_id)).scalar_one_or_none()
        line_items = db.execute(select(POLineItem).where(POLineItem.po_id == po.id)).scalars().all()
        skus = {s.id: s for s in db.execute(select(SKU).where(SKU.shop_id == po.shop_id)).scalars().all()}

        item_list = ", ".join(
            f"{skus[li.sku_id].name} ×{li.qty:.0f}" for li in line_items if li.sku_id in skus
        )
        body_text = (
            f"📦 New PO from {shop.name}\n"
            f"Supplier: {supplier.name if supplier else 'N/A'}\n"
            f"Items: {item_list}\n"
            f"Total: ₹{po.total_cost:.2f}\n\n"
            f"Please confirm or edit."
        )

        payload = {
            "messaging_product": "whatsapp",
            "to": shop.owner_phone,
            "type": "interactive",
            "interactive": {
                "type": "button",
                "body": {"text": body_text},
                "action": {
                    "buttons": [
                        {"type": "reply", "reply": {"id": f"confirm_{po_id}", "title": "Confirm ✓"}},
                        {"type": "reply", "reply": {"id": f"edit_{po_id}", "title": "Edit"}},
                    ]
                },
            },
        }

        success = await _send_wa_message(payload)
        if not success:
            # Fallback to email
            from integrations.sendgrid import send_po_email
            await send_po_email(supplier, po, line_items)


async def confirm_and_send_po(po_id: str) -> None:
    """
    Mark PO as confirmed, then send to each supplier via WhatsApp or email.
    """
    import os, uuid
    from datetime import datetime, timezone
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import sessionmaker

    DATABASE_URL_SYNC = os.getenv("DATABASE_URL", "").replace("+asyncpg", "+psycopg2")
    engine = create_engine(DATABASE_URL_SYNC)
    SessionLocal = sessionmaker(bind=engine)

    with SessionLocal() as db:
        from models import PurchaseOrder, POLineItem, SKU, Shop, Supplier

        po = db.execute(select(PurchaseOrder).where(PurchaseOrder.id == uuid.UUID(po_id))).scalar_one_or_none()
        if not po or po.status in ("sent", "cancelled"):
            return

        shop = db.execute(select(Shop).where(Shop.id == po.shop_id)).scalar_one_or_none()
        supplier = db.execute(select(Supplier).where(Supplier.id == po.supplier_id)).scalar_one_or_none()
        line_items = db.execute(select(POLineItem).where(POLineItem.po_id == po.id)).scalars().all()
        skus = {s.id: s for s in db.execute(select(SKU).where(SKU.shop_id == po.shop_id)).scalars().all()}

        if not supplier or not shop:
            return

        item_lines = "\n".join(
            f"  • {skus[li.sku_id].name}: {li.qty:.0f} {skus[li.sku_id].unit} @ ₹{li.unit_price:.2f}"
            for li in line_items if li.sku_id in skus
        )
        delivery_date = line_items[0].expected_delivery.isoformat() if line_items and line_items[0].expected_delivery else "TBD"
        msg_text = (
            f"🛒 Purchase Order from {shop.name}\n"
            f"{item_lines}\n"
            f"Delivery by: {delivery_date}\n"
            f"Total: ₹{po.total_cost:.2f}"
        )

        sent = False
        if supplier.whatsapp_number:
            payload = {
                "messaging_product": "whatsapp",
                "to": supplier.whatsapp_number,
                "type": "text",
                "text": {"body": msg_text},
            }
            sent = await _send_wa_message(payload)

        if not sent and supplier.email:
            from integrations.sendgrid import send_po_email
            await send_po_email(supplier, po, line_items)

        # NOTE: Status updates are handled by the calling route, not here.
        # This function is purely for sending the notification.


async def send_alert_notification(shop_id: str, alert: Any) -> None:
    """Send WhatsApp text notification to shop owner for a new alert."""
    import uuid
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import sessionmaker
    import os

    DATABASE_URL_SYNC = os.getenv("DATABASE_URL", "").replace("+asyncpg", "+psycopg2")
    engine = create_engine(DATABASE_URL_SYNC)
    SessionLocal = sessionmaker(bind=engine)

    with SessionLocal() as db:
        from models import Shop
        shop = db.execute(select(Shop).where(Shop.id == uuid.UUID(shop_id))).scalar_one_or_none()
        if not shop:
            return

    icons = {"low_stock": "⚠️", "near_expiry": "🕐", "dead_stock": "💤"}
    icon = icons.get(alert.type, "🔔")
    text = f"{icon} PileUp AI Alert: {alert.message or alert.type}"

    payload = {
        "messaging_product": "whatsapp",
        "to": shop.owner_phone,
        "type": "text",
        "text": {"body": text},
    }
    await _send_wa_message(payload)


async def send_order_notification_to_supplier(po_id: str) -> bool:
    """
    Send WhatsApp notification to the supplier when a purchase order is placed.
    Includes: shop name, item list with quantities, total cost, expected delivery.
    Falls back to SendGrid email if WhatsApp delivery fails.
    Returns True if notification was delivered via any channel, False otherwise.
    """
    import os, uuid
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import sessionmaker

    DATABASE_URL_SYNC = os.getenv("DATABASE_URL", "").replace("+asyncpg", "+psycopg2")
    engine = create_engine(DATABASE_URL_SYNC)
    SessionLocal = sessionmaker(bind=engine)

    with SessionLocal() as db:
        from models import PurchaseOrder, POLineItem, SKU, Shop, Supplier

        po = db.execute(
            select(PurchaseOrder).where(PurchaseOrder.id == uuid.UUID(po_id))
        ).scalar_one_or_none()
        if not po:
            return False

        shop = db.execute(select(Shop).where(Shop.id == po.shop_id)).scalar_one_or_none()
        supplier = db.execute(select(Supplier).where(Supplier.id == po.supplier_id)).scalar_one_or_none()
        line_items = db.execute(select(POLineItem).where(POLineItem.po_id == po.id)).scalars().all()
        skus = {s.id: s for s in db.execute(select(SKU).where(SKU.shop_id == po.shop_id)).scalars().all()}

        if not supplier or not shop:
            return False

        item_lines = "\n".join(
            f"  • {skus[li.sku_id].name}: {li.qty:.0f} {skus[li.sku_id].unit} @ ₹{li.unit_price:.2f}"
            for li in line_items if li.sku_id in skus
        )
        delivery_date = (
            line_items[0].expected_delivery.isoformat()
            if line_items and line_items[0].expected_delivery
            else "TBD"
        )
        msg_text = (
            f"🛒 New Purchase Order from {shop.name}\n\n"
            f"Order Items:\n{item_lines}\n\n"
            f"📅 Expected Delivery: {delivery_date}\n"
            f"💰 Total: ₹{po.total_cost:.2f}\n\n"
            f"Please confirm receipt and expected delivery date.\n"
            f"— PileUp AI"
        )

        sent = False
        if supplier.whatsapp_number:
            payload = {
                "messaging_product": "whatsapp",
                "to": supplier.whatsapp_number,
                "type": "text",
                "text": {"body": msg_text},
            }
            sent = await _send_wa_message(payload)

        if not sent and supplier.email:
            from integrations.sendgrid import send_po_email
            sent = await send_po_email(supplier, po, line_items)

        return sent


async def send_forecast_ready_notification(shop_id: str, forecast_summary: list) -> None:
    """
    Send WhatsApp notification to the shop owner when the 7-day demand
    forecast is ready. Highlights top 5 SKUs by predicted restock quantity.
    """
    import uuid
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import sessionmaker
    import os

    DATABASE_URL_SYNC = os.getenv("DATABASE_URL", "").replace("+asyncpg", "+psycopg2")
    engine = create_engine(DATABASE_URL_SYNC)
    SessionLocal = sessionmaker(bind=engine)

    with SessionLocal() as db:
        from models import Shop
        shop = db.execute(
            select(Shop).where(Shop.id == uuid.UUID(shop_id))
        ).scalar_one_or_none()
        if not shop:
            return

    # Build top-5 summary sorted by effective restock quantity
    enriched = []
    for fc in forecast_summary:
        effective_qty = fc.get("predicted_qty", 0) + (fc.get("claude_adjustment", 0) or 0)
        current_stock = fc.get("current_stock", 0)
        order_qty = max(0.0, effective_qty - current_stock)
        enriched.append({
            "name": fc.get("sku_name", "Unknown"),
            "predicted": round(effective_qty),
            "order_qty": round(order_qty),
        })

    top_items = sorted(enriched, key=lambda x: x["order_qty"], reverse=True)[:5]

    item_lines = "\n".join(
        f"  • {item['name']}: {item['predicted']} units predicted, restock {item['order_qty']}"
        for item in top_items
    )

    total_skus = len(forecast_summary)
    restock_needed = sum(1 for item in enriched if item["order_qty"] > 0)

    msg_text = (
        f"📈 Your 7-day forecast is ready!\n\n"
        f"📊 {total_skus} SKUs analyzed | {restock_needed} need restock\n\n"
        f"Top items to restock:\n{item_lines}\n\n"
        f"Open your PileUp AI dashboard to view full forecast & auto-generate purchase orders.\n\n"
        f"🤖 Powered by PileUp AI"
    )

    payload = {
        "messaging_product": "whatsapp",
        "to": shop.owner_phone,
        "type": "text",
        "text": {"body": msg_text},
    }
    await _send_wa_message(payload)
