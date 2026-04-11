"""
Seed suppliers for PileUp AI based on the 20 SKUs in sample_sales.csv.
Run: python data/seed_suppliers.py
Requires: pip install httpx (already in requirements.txt)
"""
import httpx
import json

BASE_URL = "http://localhost:8000/api/v1"

# Suppliers grouped by product category (matching sample_sales.csv SKUs)
SUPPLIERS = [
    {
        "name": "Annapoorna Wholesale Traders",
        "whatsapp_number": "+919876500001",
        "email": "orders@annapoorna.in",
        "items_supplied": ["rice", "dal", "sugar", "atta", "basmati", "ghee"],
        "lead_time_days": 2,
    },
    {
        "name": "HUL Authorized Distributor",
        "whatsapp_number": "+919876500002",
        "email": "hul.dist@gmail.com",
        "items_supplied": ["Surf Excel", "Red Label tea", "Horlicks"],
        "lead_time_days": 3,
    },
    {
        "name": "Parle Products Distributor",
        "whatsapp_number": "+919876500003",
        "email": "parle.dist@gmail.com",
        "items_supplied": ["Parle-G"],
        "lead_time_days": 3,
    },
    {
        "name": "Nestle India Distributor",
        "whatsapp_number": "+919876500004",
        "email": "nestle.dist@gmail.com",
        "items_supplied": ["Maggi"],
        "lead_time_days": 4,
    },
    {
        "name": "ITC Foods Distributor",
        "whatsapp_number": "+919876500005",
        "email": "itc.foods@gmail.com",
        "items_supplied": ["Aashirvaad atta"],
        "lead_time_days": 3,
    },
    {
        "name": "Amul (GCMMF) Distributor",
        "whatsapp_number": "+919876500006",
        "email": "amul.dist@gmail.com",
        "items_supplied": ["Amul butter"],
        "lead_time_days": 2,
    },
    {
        "name": "Coca-Cola India Distributor",
        "whatsapp_number": "+919876500007",
        "email": "cocacola.dist@gmail.com",
        "items_supplied": ["Maaza", "oil", "coconut oil"],
        "lead_time_days": 3,
    },
    {
        "name": "Daily Fresh Bakery & Farms",
        "whatsapp_number": "+919876500008",
        "email": "dailyfresh@gmail.com",
        "items_supplied": ["bread", "eggs"],
        "lead_time_days": 1,
    },
    {
        "name": "Spice Farm Traders",
        "whatsapp_number": "+919876500009",
        "email": "spicefarm@gmail.com",
        "items_supplied": ["turmeric", "chilli powder"],
        "lead_time_days": 2,
    },
]


def main():
    print(f"Seeding {len(SUPPLIERS)} suppliers to {BASE_URL}...\n")
    success = 0
    failed = 0

    with httpx.Client(timeout=10) as client:
        for s in SUPPLIERS:
            try:
                resp = client.post(f"{BASE_URL}/suppliers", json=s)
                if resp.status_code == 201:
                    data = resp.json()
                    print(f"  ✅ Created: {s['name']} (id: {data['id']})")
                    print(f"     Items: {', '.join(s['items_supplied'])}")
                    success += 1
                else:
                    print(f"  ❌ Failed:  {s['name']} — {resp.status_code}: {resp.text}")
                    failed += 1
            except Exception as e:
                print(f"  ❌ Error:   {s['name']} — {e}")
                failed += 1

    print(f"\n{'='*50}")
    print(f"Done! ✅ {success} created, ❌ {failed} failed.")


if __name__ == "__main__":
    main()
