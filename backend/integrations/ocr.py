"""
OCR integration: Google Vision API + Claude structuring.
Fallback: regex-based parsing when Vision key is not set.
"""
from __future__ import annotations
import os
import sentry_sdk
from typing import Optional

GOOGLE_VISION_KEY = os.getenv("GOOGLE_VISION_KEY", "")


async def extract_ledger(image_bytes: bytes) -> str:
    """
    Extract text from a ledger image.
    Primary: Google Cloud Vision DOCUMENT_TEXT_DETECTION.
    Fallback: Tesseract OCR with image preprocessing.
    """
    from dotenv import load_dotenv
    load_dotenv(override=True)
    google_key = os.getenv("GOOGLE_VISION_KEY", "")

    if google_key:
        try:
            print("[OCR] Trying Google Vision API...")
            raw_text = await _extract_google_vision(image_bytes, google_key)
            if raw_text.strip():
                print(f"[OCR] Google Vision extracted {len(raw_text)} chars")
                return raw_text
            print("[OCR] Google Vision returned empty text")
        except Exception as e:
            print(f"[OCR] Google Vision failed: {e}")
            sentry_sdk.capture_exception(e)

    # Next try EasyOCR since it handles unstructured ledgers extremely well
    try:
        print("[OCR] Trying EasyOCR via ThreadPool...")
        raw_text = await _extract_easyocr(image_bytes)
        if raw_text.strip():
            print(f"[OCR] EasyOCR extracted {len(raw_text)} chars")
            return raw_text
        print("[OCR] EasyOCR returned empty text")
    except Exception as e:
        print(f"[OCR] EasyOCR failed: {e}")
        sentry_sdk.capture_exception(e)

    # Finally, fallback to strict Tesseract OCR
    try:
        print("[OCR] Trying Tesseract OCR...")
        raw_text = await _extract_tesseract(image_bytes)
        if raw_text.strip():
            print(f"[OCR] Tesseract extracted {len(raw_text)} chars: {raw_text[:200]!r}")
            return raw_text
        print("[OCR] Tesseract returned empty text")
    except Exception as e:
        print(f"[OCR] Tesseract failed: {e}")
        import traceback
        traceback.print_exc()
        sentry_sdk.capture_exception(e)

    return ""

async def _extract_tesseract(image_bytes: bytes) -> str:
    """Use pytesseract (Tesseract OCR) for local text extraction with preprocessing."""
    import asyncio

    def do_ocr():
        import pytesseract
        from PIL import Image, ImageFilter, ImageEnhance
        import io

        img = Image.open(io.BytesIO(image_bytes))

        # Convert to grayscale for better OCR accuracy
        img = img.convert("L")

        # Increase contrast
        enhancer = ImageEnhance.Contrast(img)
        img = enhancer.enhance(2.0)

        # Sharpen
        img = img.filter(ImageFilter.SHARPEN)

        # Use PSM 6 (assume single uniform block of text) for ledger-style images
        custom_config = r'--oem 3 --psm 6'
        text = pytesseract.image_to_string(img, config=custom_config)

        # Also try PSM 3 (fully automatic) if PSM 6 returns little
        if len(text.strip()) < 10:
            text2 = pytesseract.image_to_string(img, config=r'--oem 3 --psm 3')
            if len(text2.strip()) > len(text.strip()):
                text = text2

        return text

    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, do_ocr)


async def _extract_easyocr(image_bytes: bytes) -> str:
    """Use EasyOCR for text extraction, which handles chaotic Indian ledgers well."""
    import asyncio

    def do_ocr():
        import easyocr
        import numpy as np
        from PIL import Image
        import io

        # Load into memory targeting CPU safely to avoid CUDA delays
        reader = easyocr.Reader(['en'], gpu=False, verbose=False)
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        img_np = np.array(img)
        
        # Pull text blocks 
        # (detail=0 returns [str, str, str])
        result = reader.readtext(img_np, detail=0)
        return "\n".join(result)

    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, do_ocr)

async def _extract_google_vision(image_bytes: bytes, api_key: str) -> str:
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
            f"https://vision.googleapis.com/v1/images:annotate?key={api_key}",
            json=payload,
        )
        data = resp.json()

    responses = data.get("responses", [{}])
    full_text = responses[0].get("fullTextAnnotation", {}).get("text", "")
    return full_text


async def structure_with_claude(raw_text: str, shop_id: str) -> list[dict]:
    """
    Parse raw OCR text into [{sku_name, qty_sold, sale_date}] records.
    Uses regex-based parsing (Anthropic API not configured).
    Returns list of OCR record dicts for human review.
    """
    if not raw_text.strip():
        print("[OCR] No text to parse — returning empty")
        return []

    print(f"[OCR] Parsing {len(raw_text)} chars with regex parser")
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
