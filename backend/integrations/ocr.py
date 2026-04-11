"""
OCR integration: Google Vision API + EasyOCR fallback + Claude structuring.
"""
from __future__ import annotations
import os
import sentry_sdk
import asyncio
from typing import Optional

GOOGLE_VISION_KEY = os.getenv("GOOGLE_VISION_KEY", "")

# EasyOCR reader is heavy to initialize (~1-2s), so cache it globally
_easyocr_reader = None


def _get_easyocr_reader():
    """Lazily initialize and cache the EasyOCR reader."""
    global _easyocr_reader
    if _easyocr_reader is None:
        import easyocr
        # English covers grocery names, numbers, and dates on most ledgers.
        # Hindi/Tamil scripts conflict in EasyOCR (different script groups).
        _easyocr_reader = easyocr.Reader(
            ["en"],
            gpu=False,  # CPU mode (works in Docker without CUDA)
            verbose=False,
        )
        print("EasyOCR reader initialized (en)")
    return _easyocr_reader


async def extract_ledger(image_bytes: bytes) -> str:
    """
    Extract text from a ledger image.
    Primary: Google Cloud Vision DOCUMENT_TEXT_DETECTION.
    Fallback: EasyOCR (deep learning, handles handwriting well).
    """
    # Try Google Vision first (if key is set)
    if GOOGLE_VISION_KEY:
        try:
            raw_text = await _extract_google_vision(image_bytes)
            if raw_text.strip():
                return raw_text
        except Exception as e:
            sentry_sdk.capture_exception(e)

    # Fallback: EasyOCR (free, open source, good with handwriting)
    return await _extract_easyocr(image_bytes)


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


async def _extract_easyocr(image_bytes: bytes) -> str:
    """Extract text using EasyOCR (deep learning based, good for handwriting)."""
    try:
        from PIL import Image
        import io

        # Run EasyOCR in a thread to avoid blocking the async event loop
        def _run_ocr():
            import numpy as np
            reader = _get_easyocr_reader()
            # Convert bytes → PIL → resize if too large → numpy array
            img = Image.open(io.BytesIO(image_bytes)).convert("RGB")

            # Resize large images to speed up OCR (max 1500px on longest side)
            MAX_DIM = 1500
            w, h = img.size
            if max(w, h) > MAX_DIM:
                scale = MAX_DIM / max(w, h)
                new_w, new_h = int(w * scale), int(h * scale)
                img = img.resize((new_w, new_h), Image.LANCZOS)
                print(f"Resized image from {w}x{h} to {new_w}x{new_h} for OCR")

            img_array = np.array(img)
            results = reader.readtext(
                img_array,
                detail=1,        # Returns [bbox, text, confidence]
                paragraph=False,  # Don't merge into paragraphs
            )
            # Sort by vertical position (top to bottom), then left to right
            results.sort(key=lambda r: (r[0][0][1], r[0][0][0]))
            # Join all detected text lines
            lines = [text for _, text, conf in results if conf > 0.1]
            return "\n".join(lines)

        loop = asyncio.get_event_loop()
        text = await loop.run_in_executor(None, _run_ocr)
        return text
    except Exception as e:
        sentry_sdk.capture_exception(e)
        print(f"EasyOCR error: {e}")
        return ""


async def structure_with_claude(raw_text: str, shop_id: str) -> list[dict]:
    """
    Parse raw OCR text into [{sku_name, qty_sold, sale_date}] via Claude.
    Falls back to regex-based parsing if Claude is unavailable.
    Returns list of OCR record dicts for human review.
    """
    import json
    import anthropic
    from datetime import date

    ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
    today = date.today().isoformat()

    # If no valid API key, use regex fallback directly
    if not ANTHROPIC_API_KEY or "xxx" in ANTHROPIC_API_KEY or not raw_text.strip():
        print("Claude API key not set — using regex fallback parser")
        return _parse_with_regex(raw_text)

    prompt = f"""You are an expert at reading messy OCR text extracted from handwritten Indian kirana/grocery store sales ledgers.

The text below was extracted via OCR and may contain:
- Garbled characters, mixed scripts (Tamil, Hindi, English)
- Missing or partial item names
- Numbers that may be misread (e.g., "0" read as "O", "1" as "l")
- Dates in DD-MM-YYYY or DD/MM/YYYY format
- Lines without clear structure

Your task: Extract every sales record you can identify. For each record, provide:
- sku_name: The item/product name. Fix obvious OCR errors (e.g., "rlce" → "rice", "Parle G" → "Parle-G"). Use common Indian grocery item names.
- qty_sold: The quantity as a number. If unclear, make your best guess.
- sale_date: In YYYY-MM-DD format. If no date is visible, use {today}.

Return ONLY a valid JSON array. No explanations, no markdown, just the array.
If you cannot extract any records at all, return an empty array: []

OCR Text:
{raw_text[:4000]}"""

    try:
        client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
        message = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=2048,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = message.content[0].text.strip()
        # Strip markdown code fences if present
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        # Find the JSON array in the response
        start = raw.find("[")
        end = raw.rfind("]")
        if start != -1 and end != -1:
            raw = raw[start:end + 1]
        records = json.loads(raw)
        # Validate and clean records
        cleaned = []
        for r in records:
            if isinstance(r, dict) and "sku_name" in r:
                cleaned.append({
                    "sku_name": str(r.get("sku_name", "")).strip(),
                    "qty_sold": float(r.get("qty_sold", 0)),
                    "sale_date": str(r.get("sale_date", today)),
                })
        if cleaned:
            return cleaned
        # If Claude returned empty, try regex as last resort
        return _parse_with_regex(raw_text)
    except Exception as e:
        sentry_sdk.capture_exception(e)
        print(f"Claude structuring error: {e} — falling back to regex parser")
        return _parse_with_regex(raw_text)


def _parse_with_regex(raw_text: str) -> list[dict]:
    """
    Fallback: extract records from OCR text using regex patterns.
    Handles two formats:
    1. Single-line: "rice 25 10-04-2026"
    2. EasyOCR multi-line: each token (item/qty/date) on its own line
    """
    import re
    from datetime import date

    today = date.today().isoformat()

    # Common Indian grocery item names to match against
    known_items = [
        "rice", "dal", "atta", "sugar", "oil", "salt", "milk", "bread", "eggs",
        "parle-g", "parle g", "parle", "pahle", "maggi", "maaza", "maza",
        "biscuit", "tea", "coffee", "ghee", "paneer", "curd", "butter",
        "soap", "shampoo", "detergent", "onion", "potato", "tomato",
        "chilli", "turmeric", "cumin", "mustard", "sice",
    ]

    # Corrections for common OCR misreads
    ocr_corrections = {
        "pahle": "Parle-G", "pahle-6": "Parle-G", "parle": "Parle-G",
        "sice": "Rice", "rlce": "Rice", "maza": "Maaza",
    }

    date_pattern = re.compile(r'(\d{1,2})[-/](\d{1,2})[-/](\d{4})')
    pure_number = re.compile(r'^\d+$')

    lines = raw_text.strip().split('\n')

    # Classify each line as: item_name, quantity, date, or skip
    tokens = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        line_lower = line.lower().strip('_- .:;|')

        # Skip headers
        if any(h in line_lower for h in ['daily', 'sales', 'ledger', 'item', 'qty', 'date', 'quantity']):
            continue

        # Check if it's a date
        date_match = date_pattern.search(line)
        if date_match:
            d, m, y = date_match.group(1), date_match.group(2), date_match.group(3)
            try:
                # Validate the date is real (rejects day=0, month=13, etc.)
                from datetime import datetime as dt
                parsed = f"{y}-{m.zfill(2)}-{d.zfill(2)}"
                dt.strptime(parsed, "%Y-%m-%d")  # Throws if invalid
                tokens.append({"type": "date", "value": parsed})
            except Exception:
                pass  # Invalid date — skip it
            continue

        # Check if it's a pure number (quantity)
        digits_only = re.sub(r'[^0-9]', '', line)
        if pure_number.match(line.strip()) or (digits_only and len(digits_only) == len(line.strip())):
            num = int(digits_only)
            if 1 <= num <= 9999:
                tokens.append({"type": "qty", "value": num})
            continue

        # Check if it matches a known item
        matched_item = None
        for item in known_items:
            if item in line_lower:
                corrected = ocr_corrections.get(item, item.title())
                matched_item = corrected
                break

        if matched_item:
            tokens.append({"type": "item", "value": matched_item})
        elif len(line_lower) >= 2 and not line_lower.isdigit():
            # Unknown text — might be an item name we don't recognize
            cleaned = re.sub(r'[|=_\-\d]+', ' ', line).strip()
            if cleaned and len(cleaned) >= 2:
                tokens.append({"type": "item", "value": cleaned[:30]})

    # Now assemble tokens into records by grouping: item + qty + date
    records = []
    current = {"sku_name": None, "qty_sold": None, "sale_date": today}

    for tok in tokens:
        if tok["type"] == "item":
            # If we already have an item, save the current record first
            if current["sku_name"] and current["qty_sold"]:
                records.append({
                    "sku_name": current["sku_name"],
                    "qty_sold": float(current["qty_sold"]),
                    "sale_date": current["sale_date"],
                })
            current = {"sku_name": tok["value"], "qty_sold": None, "sale_date": today}
        elif tok["type"] == "qty":
            if current["sku_name"]:
                current["qty_sold"] = tok["value"]
            # else: qty before item, might be leftover — skip
        elif tok["type"] == "date":
            if current["sku_name"]:
                current["sale_date"] = tok["value"]

    # Don't forget the last record
    if current["sku_name"] and current["qty_sold"]:
        records.append({
            "sku_name": current["sku_name"],
            "qty_sold": float(current["qty_sold"]),
            "sale_date": current["sale_date"],
        })

    return records
