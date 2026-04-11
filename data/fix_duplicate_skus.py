"""
One-time fix: CSV upload created duplicate SKUs without supplier_id.
This script reassigns all sales to the supplier-linked originals, then deletes duplicates.
Run: python data/fix_duplicate_skus.py
"""
import os
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "").replace("+asyncpg", "+psycopg2")
engine = create_engine(DATABASE_URL)
Session = sessionmaker(bind=engine)

with Session() as db:
    # Find all duplicate SKU names
    dupes = db.execute(text(
        "SELECT name FROM skus GROUP BY name HAVING COUNT(*) > 1 ORDER BY name"
    )).fetchall()

    print(f"Found {len(dupes)} duplicate SKU names to fix.\n")
    fixed = 0

    for (sku_name,) in dupes:
        # Keeper = has supplier_id (seeded)
        keeper = db.execute(text(
            "SELECT id FROM skus WHERE name = :n AND supplier_id IS NOT NULL LIMIT 1"
        ), {"n": sku_name}).fetchone()

        # Orphan = no supplier_id (CSV-auto-created)
        orphan = db.execute(text(
            "SELECT id FROM skus WHERE name = :n AND supplier_id IS NULL LIMIT 1"
        ), {"n": sku_name}).fetchone()

        if not keeper or not orphan:
            print(f"  ⚠️  Skipping '{sku_name}' — can't determine keeper/orphan")
            continue

        keeper_id, orphan_id = str(keeper[0]), str(orphan[0])

        # Reassign sales from orphan -> keeper
        result = db.execute(text(
            "UPDATE sales SET sku_id = :k WHERE sku_id = :o"
        ), {"k": keeper_id, "o": orphan_id})
        moved = result.rowcount

        # Delete orphan forecasts
        db.execute(text("DELETE FROM forecasts WHERE sku_id = :o"), {"o": orphan_id})

        # Delete orphan SKU
        db.execute(text("DELETE FROM skus WHERE id = :o"), {"o": orphan_id})

        print(f"  ✅ {sku_name:20s} | sales reassigned: {moved:4d} | orphan deleted: {orphan_id[:8]}…")
        fixed += 1

    db.commit()
    print(f"\n{'='*55}")
    print(f"Done! Fixed {fixed} duplicate SKUs.")

    # Verify
    remaining = db.execute(text(
        "SELECT name, COUNT(*) FROM skus GROUP BY name HAVING COUNT(*) > 1"
    )).fetchall()
    if remaining:
        print(f"⚠️  Still {len(remaining)} duplicates remaining!")
    else:
        total = db.execute(text("SELECT COUNT(*) FROM skus")).scalar()
        sales_total = db.execute(text("SELECT COUNT(*) FROM sales")).scalar()
        print(f"✅ All clean! {total} SKUs, {sales_total} sales records.")
