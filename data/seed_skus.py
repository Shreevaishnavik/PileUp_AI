"""
Seed SKUs for PileUp AI based on the 20 products in sample_sales.csv.
Fetches supplier IDs dynamically from the API, then creates SKUs linked to them.
Run: python data/seed_skus.py
"""
import httpx

BASE_URL = "http://localhost:8000/api/v1"

# 20 SKUs matching sample_sales.csv exactly, with realistic Indian kirana data
# unit_price is in PAISE (₹1 = 100 paise)
SKUS = [
    # ── Staples (Annapoorna Wholesale Traders) ──
    {"name": "rice",           "unit": "kg",     "current_stock": 50.0,  "reorder_point": 10.0, "unit_price": 4500,  "is_perishable": False, "supplier_key": "rice"},
    {"name": "dal",            "unit": "kg",     "current_stock": 30.0,  "reorder_point": 8.0,  "unit_price": 12000, "is_perishable": False, "supplier_key": "dal"},
    {"name": "sugar",          "unit": "kg",     "current_stock": 40.0,  "reorder_point": 10.0, "unit_price": 4200,  "is_perishable": False, "supplier_key": "sugar"},
    {"name": "atta",           "unit": "kg",     "current_stock": 30.0,  "reorder_point": 10.0, "unit_price": 3500,  "is_perishable": False, "supplier_key": "atta"},
    {"name": "basmati",        "unit": "kg",     "current_stock": 20.0,  "reorder_point": 5.0,  "unit_price": 8000,  "is_perishable": False, "supplier_key": "basmati"},
    {"name": "ghee",           "unit": "kg",     "current_stock": 10.0,  "reorder_point": 3.0,  "unit_price": 55000, "is_perishable": False, "supplier_key": "ghee"},
    # ── Edible Oils (Coca-Cola India Distributor) ──
    {"name": "oil",            "unit": "L",      "current_stock": 20.0,  "reorder_point": 5.0,  "unit_price": 15000, "is_perishable": False, "supplier_key": "oil"},
    {"name": "coconut oil",    "unit": "L",      "current_stock": 15.0,  "reorder_point": 4.0,  "unit_price": 20000, "is_perishable": False, "supplier_key": "coconut oil"},
    # ── HUL Products ──
    {"name": "Surf Excel",     "unit": "pack",   "current_stock": 25.0,  "reorder_point": 8.0,  "unit_price": 20000, "is_perishable": False, "supplier_key": "Surf Excel"},
    {"name": "Red Label tea",  "unit": "pack",   "current_stock": 20.0,  "reorder_point": 5.0,  "unit_price": 28000, "is_perishable": False, "supplier_key": "Red Label tea"},
    {"name": "Horlicks",       "unit": "pack",   "current_stock": 15.0,  "reorder_point": 4.0,  "unit_price": 32500, "is_perishable": False, "supplier_key": "Horlicks"},
    # ── Beverages ──
    {"name": "Maaza",          "unit": "bottle", "current_stock": 48.0,  "reorder_point": 12.0, "unit_price": 4000,  "is_perishable": True,  "shelf_life_days": 90,  "supplier_key": "Maaza"},
    # ── Parle ──
    {"name": "Parle-G",        "unit": "pack",   "current_stock": 60.0,  "reorder_point": 20.0, "unit_price": 1000,  "is_perishable": False, "supplier_key": "Parle-G"},
    # ── Nestle ──
    {"name": "Maggi",          "unit": "pack",   "current_stock": 50.0,  "reorder_point": 15.0, "unit_price": 1400,  "is_perishable": False, "supplier_key": "Maggi"},
    # ── ITC ──
    {"name": "Aashirvaad atta","unit": "kg",     "current_stock": 25.0,  "reorder_point": 8.0,  "unit_price": 5500,  "is_perishable": False, "supplier_key": "Aashirvaad atta"},
    # ── Amul ──
    {"name": "Amul butter",    "unit": "pack",   "current_stock": 15.0,  "reorder_point": 5.0,  "unit_price": 5500,  "is_perishable": True,  "shelf_life_days": 30,  "supplier_key": "Amul butter"},
    # ── Fresh / Perishables (Daily Fresh Bakery & Farms) ──
    {"name": "bread",          "unit": "loaf",   "current_stock": 10.0,  "reorder_point": 5.0,  "unit_price": 4000,  "is_perishable": True,  "shelf_life_days": 3,   "supplier_key": "bread"},
    {"name": "eggs",           "unit": "dozen",  "current_stock": 12.0,  "reorder_point": 3.0,  "unit_price": 9000,  "is_perishable": True,  "shelf_life_days": 10,  "supplier_key": "eggs"},
    # ── Spices (Spice Farm Traders) ──
    {"name": "turmeric",       "unit": "pack",   "current_stock": 20.0,  "reorder_point": 5.0,  "unit_price": 3500,  "is_perishable": False, "supplier_key": "turmeric"},
    {"name": "chilli powder",  "unit": "pack",   "current_stock": 20.0,  "reorder_point": 5.0,  "unit_price": 4000,  "is_perishable": False, "supplier_key": "chilli powder"},
]


def build_supplier_map(suppliers: list) -> dict:
    """Build a map: item_name → supplier_id"""
    mapping = {}
    for sup in suppliers:
        for item in (sup.get("items_supplied") or []):
            mapping[item] = sup["id"]
    return mapping


def main():
    with httpx.Client(timeout=15) as client:
        # 1. Fetch existing suppliers
        print("Fetching suppliers from API...")
        resp = client.get(f"{BASE_URL}/suppliers")
        if resp.status_code != 200:
            print(f"❌ Could not fetch suppliers: {resp.status_code} {resp.text}")
            return
        suppliers = resp.json()
        print(f"   Found {len(suppliers)} suppliers.\n")

        if not suppliers:
            print("❌ No suppliers found. Run seed_suppliers.py first!")
            return

        supplier_map = build_supplier_map(suppliers)

        # 2. Create SKUs
        print(f"Creating {len(SKUS)} SKUs...\n")
        success = 0
        failed = 0

        for sku in SKUS:
            supplier_key = sku.pop("supplier_key")
            supplier_id = supplier_map.get(supplier_key)

            payload = {**sku}
            if supplier_id:
                payload["supplier_id"] = supplier_id
            if "shelf_life_days" not in payload:
                payload["shelf_life_days"] = None

            resp = client.post(f"{BASE_URL}/skus", json=payload)
            if resp.status_code == 201:
                data = resp.json()
                sup_name = next((s["name"] for s in suppliers if s["id"] == supplier_id), "—")
                print(f"  ✅ {sku['name']:20s} ({sku['unit']:6s}) | stock={sku['current_stock']:5.0f} | supplier: {sup_name}")
                success += 1
            elif resp.status_code == 409:
                print(f"  ⏭️  {sku['name']:20s} — already exists, skipping")
                success += 1
            else:
                print(f"  ❌ {sku['name']:20s} — {resp.status_code}: {resp.text}")
                failed += 1

        print(f"\n{'='*60}")
        print(f"Done! ✅ {success} SKUs created/skipped, ❌ {failed} failed.")
        print(f"\nNext: Upload sales CSV at http://localhost:5173 → Sales section")


if __name__ == "__main__":
    main()
