import io
from typing import List
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from dependencies import get_current_shop
from models import Shop, Sale
from schemas import OCRExtractOut, OCRConfirmIn, OCRRecord, CSVUploadResult

router = APIRouter(tags=["ocr"])


@router.post("/ocr/upload", response_model=OCRExtractOut)
async def ocr_upload(
    file: UploadFile = File(...),
    current_shop: Shop = Depends(get_current_shop),
):
    """Accept ledger image, extract text via Google Vision, structure via Claude."""
    image_bytes = await file.read()

    from integrations.ocr import extract_ledger, structure_with_claude
    raw_text = await extract_ledger(image_bytes)
    records = await structure_with_claude(raw_text, str(current_shop.id))

    return OCRExtractOut(raw_text=raw_text, records=records)


@router.post("/ocr/confirm", response_model=CSVUploadResult)
async def ocr_confirm(
    payload: OCRConfirmIn,
    current_shop: Shop = Depends(get_current_shop),
    db: AsyncSession = Depends(get_db),
):
    """Ingest reviewed OCR records into the sales table."""
    from sqlalchemy import select
    from models import SKU
    from thefuzz import process
    from datetime import date

    sku_result = await db.execute(
        select(SKU).where(SKU.shop_id == current_shop.id)
    )
    skus = sku_result.scalars().all()
    sku_map = {s.name.lower(): s.id for s in skus}
    sku_names_list = list(sku_map.keys())

    inserted = 0
    errors = []

    for record in payload.records:
        try:
            if not sku_names_list:
                errors.append({"sku_name": record.sku_name, "error": "No SKUs registered"})
                continue
            match, score = process.extractOne(record.sku_name.lower(), sku_names_list)
            if score < 60:
                errors.append({"sku_name": record.sku_name, "error": f"No SKU match (score={score})"})
                continue
            sale = Sale(
                shop_id=current_shop.id,
                sku_id=sku_map[match],
                qty_sold=record.qty_sold,
                sale_date=record.sale_date,
                source="ocr",
            )
            db.add(sale)
            inserted += 1
        except Exception as e:
            errors.append({"sku_name": record.sku_name, "error": str(e)})

    await db.commit()
    return CSVUploadResult(inserted=inserted, errors=errors)
