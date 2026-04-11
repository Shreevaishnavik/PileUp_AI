import asyncio

async def test():
    from integrations.ocr import extract_ledger, structure_with_claude

    # Test with the handwritten ledger (the one Tesseract failed on)
    with open("/tmp/test_handwritten.png", "rb") as f:
        img_bytes = f.read()

    print("=== EasyOCR on HANDWRITTEN ledger ===")
    raw_text = await extract_ledger(img_bytes)
    print(f"Raw text:\n{raw_text}")
    print("---")
    records = await structure_with_claude(raw_text, "test-shop")
    print(f"Extracted {len(records)} records:")
    for r in records:
        print(f"  {r}")

    # Also test the typed one
    print()
    print("=== EasyOCR on TYPED ledger ===")
    with open("/tmp/test_typed.png", "rb") as f:
        img_bytes2 = f.read()
    raw_text2 = await extract_ledger(img_bytes2)
    print(f"Raw text:\n{raw_text2}")
    print("---")
    records2 = await structure_with_claude(raw_text2, "test-shop")
    print(f"Extracted {len(records2)} records:")
    for r in records2:
        print(f"  {r}")

asyncio.run(test())
