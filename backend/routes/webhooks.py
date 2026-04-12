import os
import hmac
import hashlib
from fastapi import APIRouter, Request, Response, HTTPException, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from database import get_db
from models import PurchaseOrder

router = APIRouter(tags=["webhooks"])


def _get_meta_token() -> str:
    """Read token fresh each call from .env."""
    from dotenv import load_dotenv
    load_dotenv(override=True)
    return os.getenv("META_WHATSAPP_TOKEN", "")


def _verify_meta_signature(body: bytes, signature_header: str) -> bool:
    """Verify the X-Hub-Signature-256 header from Meta."""
    token = _get_meta_token()
    expected = "sha256=" + hmac.new(
        token.encode(), body, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature_header or "")


@router.get("/webhooks/whatsapp")
async def whatsapp_verify(
    hub_mode: str = Query(alias="hub.mode"),
    hub_verify_token: str = Query(alias="hub.verify_token"),
    hub_challenge: str = Query(alias="hub.challenge"),
):
    """Meta webhook verification challenge."""
    if hub_mode == "subscribe" and hub_verify_token == _get_meta_token():
        return Response(content=hub_challenge, media_type="text/plain")
    raise HTTPException(status_code=403, detail="Verification failed")


@router.post("/webhooks/whatsapp")
async def whatsapp_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    """Handle incoming WhatsApp messages (button replies for PO confirms)."""
    body = await request.body()
    sig = request.headers.get("X-Hub-Signature-256", "")
    if not _verify_meta_signature(body, sig):
        raise HTTPException(status_code=403, detail="Invalid signature")

    payload = await request.json()

    try:
        entries = payload.get("entry", [])
        for entry in entries:
            for change in entry.get("changes", []):
                value = change.get("value", {})

                # Handle button replies
                for message in value.get("messages", []):
                    msg_type = message.get("type")

                    if msg_type == "interactive":
                        reply = message.get("interactive", {}).get("button_reply", {})
                        reply_id = reply.get("id", "")

                        if reply_id.startswith("confirm_"):
                            po_id = reply_id.replace("confirm_", "")
                            from integrations.whatsapp import confirm_and_send_po
                            await confirm_and_send_po(po_id)

                        elif reply_id.startswith("edit_"):
                            po_id = reply_id.replace("edit_", "")
                            # Return deep link — handled on frontend
                            pass

                    elif msg_type == "image":
                        # OCR ledger photo — trigger OCR pipeline
                        media_id = message.get("image", {}).get("id")
                        phone = message.get("from")
                        if media_id:
                            from tasks.forecast_task import process_whatsapp_image
                            process_whatsapp_image.delay(media_id, phone)

    except Exception as e:
        import sentry_sdk
        sentry_sdk.capture_exception(e)

    return {"status": "ok"}
