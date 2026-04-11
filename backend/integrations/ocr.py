"""
OCR integration: Google Vision API + pytesseract fallback + Claude structuring.
"""
from __future__ import annotations
import os
import sentry_sdk
import asyncio
from typing import Optional

GOOGLE_VISION_KEY = os.getenv("GOOGLE_VISION_KEY", "")


async def extract_ledger(image_bytes: bytes) -> str:
    """
    Extract text from a ledger image.
    Primary: Google Cloud Vision DOCUMENT_TEXT_DETECTION.
    Fallback: pytesseract.
    """
    # Try Google Vision
    if GOOGLE_VISION_KEY:
        try:
            raw_text = await _extract_google_vision(image_bytes)
            if raw_text.strip():
                return raw_text
        except Exception as e:
            sentry_sdk.capture_exception(e)

    # Fallback: pytesseract
    return _extract_pytesseract(image_bytes)


async def _extract_google_vision(image_bytes: bytes) -> str:
    """Use Google Vision API for DOCUMENT_TEXT_DETECTION."""
    import httpx
    import base64

    encoded = base64.b64encode(image_bytes).decode("utf-8")
    payload = {
        "requests": [{
            "image": {"content": encoded},
            "features": [{"type": "DOCUMENT_TEXT_DETECTION"}],
        }]
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            f"https://vision.googleapis.com/v1/images:annotate?key={GOOGLE_VISION_KEY}",
            json=payload,
        )
        data = resp.json()

    responses = data.get("responses", [{}])
    full_text = responses[0].get("fullTextAnnotation", {}).get("text", "")
    return full_text


def _extract_pytesseract(image_bytes: bytes) -> str:
    """Fallback OCR using pytesseract."""
    try:
        import pytesseract
        from PIL import Image
        import io
        img = Image.open(io.BytesIO(image_bytes))
        return pytesseract.image_to_string(img, lang="eng+hin+tam")
    except Exception as e:
        sentry_sdk.capture_exception(e)
        return ""


async def structure_with_claude(raw_text: str, shop_id: str) -> list[dict]:
    """
    Parse raw OCR text into [{sku_name, qty_sold, sale_date}] via Claude.
    Returns list of OCR record dicts for human review.
    """
    import json
    import anthropic

    ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
    if not ANTHROPIC_API_KEY or not raw_text.strip():
        return []

    prompt = f"""Extract sales records from this ledger text.
Return ONLY a JSON array of objects with keys: sku_name (string), qty_sold (number), sale_date (YYYY-MM-DD).
If date is unclear, use today's date.
Ledger text:
{raw_text[:3000]}"""

    try:
        client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
        message = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = message.content[0].text.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        records = json.loads(raw)
        return records
    except Exception as e:
        sentry_sdk.capture_exception(e)
        return []
