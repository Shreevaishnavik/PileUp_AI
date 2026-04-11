"""
One-time cleanup: removes duplicate SKUs from Dev Shop, keeping the supplier-linked copy.
Safe to run multiple times.
"""
import os
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

SHOP_ID = "d6ddc88a-6d46-4750-afa4-b21f9f63a75a"
DB = os.getenv("DATABASE_URL", "").replace("+asyncpg", "+psycopg2")
engine = create_engine(DB)
S = sessionmaker(bind=engine)

with S() as db:
    dupes = db.execute(text(
        f"SELECT name FROM skus WHERE shop_id='{SHOP_ID}' GROUP BY name HAVING COUNT(*)>1 ORDER BY name"
    )).fetchall()
    print(f"Found {len(dupes)} duplicate SKU name(s) to fix.\n")

    total_deleted = 0
    for (name,) in dupes:
        # Prefer keeper with supplier_id set
        keeper = db.execute(text(
            f"SELECT id FROM skus WHERE name=:n AND shop_id='{SHOP_ID}' AND supplier_id IS NOT NULL ORDER BY ctid LIMIT 1"
        ), {"n": name}).fetchone()
        if not keeper:
            keeper = db.execute(text(
                f"SELECT id FROM skus WHERE name=:n AND shop_id='{SHOP_ID}' ORDER BY ctid LIMIT 1"
            ), {"n": name}).fetchone()

        keeper_id = str(keeper[0])
        others = db.execute(text(
            f"SELECT id FROM skus WHERE name=:n AND shop_id='{SHOP_ID}' AND id!=:k"
        ), {"n": name, "k": keeper_id}).fetchall()

        for (oid,) in others:
            oid = str(oid)
            db.execute(text("UPDATE sales SET sku_id=:k WHERE sku_id=:o"), {"k": keeper_id, "o": oid})
            db.execute(text("DELETE FROM forecasts WHERE sku_id=:o"), {"o": oid})
            db.execute(text("DELETE FROM po_line_items WHERE sku_id=:o"), {"o": oid})
            db.execute(text("DELETE FROM skus WHERE id=:o"), {"o": oid})
            total_deleted += 1
        print(f"  ✅ {name:20s} — kept {keeper_id[:8]}…, deleted {len(others)} duplicate(s)")

    db.commit()

    skus = db.execute(text(f"SELECT COUNT(*) FROM skus WHERE shop_id='{SHOP_ID}'")).scalar()
    fcs  = db.execute(text(f"SELECT COUNT(*) FROM forecasts WHERE shop_id='{SHOP_ID}'")).scalar()
    dupes_left = db.execute(text(
        f"SELECT COUNT(*) FROM (SELECT name FROM skus WHERE shop_id='{SHOP_ID}' GROUP BY name HAVING COUNT(*)>1) x"
    )).scalar()
    print(f"\n{'='*55}")
    print(f"Deleted {total_deleted} duplicates.")
    print(f"Dev Shop now has: {skus} SKUs, {fcs} forecasts")
    if dupes_left == 0:
        print("✅ No duplicates remaining!")
    else:
        print(f"⚠️  {dupes_left} duplicate name(s) still remain")
