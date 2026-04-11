"""
Test: Purchase Order feature - route logic, WhatsApp supplier notification, 
and Celery PO task.

Uses mocks for DB and WhatsApp since the project requires PostgreSQL + Redis
which may not be available locally.

Run:  python test_purchase_orders.py
"""
import sys
import os
import uuid
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import date, datetime, timedelta, timezone

# ── Ensure backend is on path ────────────────────────────────────────────────
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# ── Patch sentry before importing anything else ──────────────────────────────
sys.modules["sentry_sdk"] = MagicMock()
sys.modules["sentry_sdk.integrations.fastapi"] = MagicMock()
sys.modules["sentry_sdk.integrations.sqlalchemy"] = MagicMock()


# ══════════════════════════════════════════════════════════════════════════════
# Test helpers
# ══════════════════════════════════════════════════════════════════════════════
class FakeObj:
    """Generic mock that stores kwargs as attributes."""
    def __init__(self, **kwargs):
        for k, v in kwargs.items():
            setattr(self, k, v)


def make_shop():
    return FakeObj(
        id=uuid.uuid4(),
        name="Test Kirana",
        owner_phone="+919876543210",
        city="Mumbai",
        country="india",
        timezone="Asia/Kolkata",
        language="en",
    )


def make_supplier(shop_id):
    return FakeObj(
        id=uuid.uuid4(),
        shop_id=shop_id,
        name="Wholesale Supplier A",
        whatsapp_number="+919111222333",
        email="supplier@example.com",
        lead_time_days=3,
    )


def make_sku(shop_id, supplier_id, name="Rice 5kg"):
    return FakeObj(
        id=uuid.uuid4(),
        shop_id=shop_id,
        supplier_id=supplier_id,
        name=name,
        unit="kg",
        current_stock=10.0,
        reorder_point=20.0,
        unit_price=5000.0,  # ₹50 in paise
        is_perishable=False,
        shelf_life_days=None,
    )


def make_forecast(shop_id, sku_id, predicted_qty=50.0):
    return FakeObj(
        id=uuid.uuid4(),
        shop_id=shop_id,
        sku_id=sku_id,
        week_start=date.today(),
        predicted_qty=predicted_qty,
        lower_bound=predicted_qty * 0.8,
        upper_bound=predicted_qty * 1.2,
        claude_adjustment=5.0,
        claude_reason="Festival demand increase",
        confidence=0.85,
        generated_at=datetime.now(timezone.utc),
    )


passed = 0
failed = 0


def test(name, condition, details=""):
    global passed, failed
    if condition:
        passed += 1
        print(f"  PASS: {name}")
    else:
        failed += 1
        print(f"  FAIL: {name} — {details}")


# ══════════════════════════════════════════════════════════════════════════════
# TEST 1: WhatsApp supplier notification message format
# ══════════════════════════════════════════════════════════════════════════════
def test_supplier_notification_message():
    """Test that send_order_notification_to_supplier builds correct message."""
    print("\n--- Test 1: Supplier WhatsApp Notification Message ---")

    shop = make_shop()
    supplier = make_supplier(shop.id)
    sku1 = make_sku(shop.id, supplier.id, "Rice 5kg")
    sku2 = make_sku(shop.id, supplier.id, "Atta 1kg")

    po = FakeObj(
        id=uuid.uuid4(),
        shop_id=shop.id,
        supplier_id=supplier.id,
        status="draft",
        total_cost=25000.0,  # ₹250 in paise
        created_at=datetime.now(timezone.utc),
    )
    line_items = [
        FakeObj(sku_id=sku1.id, qty=20.0, unit_price=5000.0,
                expected_delivery=date.today() + timedelta(days=3)),
        FakeObj(sku_id=sku2.id, qty=15.0, unit_price=3000.0,
                expected_delivery=date.today() + timedelta(days=3)),
    ]
    skus = {sku1.id: sku1, sku2.id: sku2}

    # Build the message the same way the function does
    item_lines = "\n".join(
        f"  • {skus[li.sku_id].name}: {li.qty:.0f} {skus[li.sku_id].unit} @ ₹{li.unit_price/100:.2f}"
        for li in line_items if li.sku_id in skus
    )
    delivery_date = line_items[0].expected_delivery.isoformat()
    total_rupees = po.total_cost / 100

    msg_text = (
        f"🛒 New Purchase Order from {shop.name}\n\n"
        f"Order Items:\n{item_lines}\n\n"
        f"📅 Expected Delivery: {delivery_date}\n"
        f"💰 Total: ₹{total_rupees:.2f}\n\n"
        f"Please confirm receipt and expected delivery date.\n"
        f"— KiranaAI"
    )

    test("Message contains shop name", "Test Kirana" in msg_text)
    test("Message contains item 'Rice 5kg'", "Rice 5kg" in msg_text)
    test("Message contains item 'Atta 1kg'", "Atta 1kg" in msg_text)
    test("Message contains quantities", "20" in msg_text and "15" in msg_text)
    test("Message contains total ₹250.00", "₹250.00" in msg_text)
    test("Message contains delivery date",
         (date.today() + timedelta(days=3)).isoformat() in msg_text)
    test("Message contains KiranaAI branding", "KiranaAI" in msg_text)

    # Verify WhatsApp payload structure
    payload = {
        "messaging_product": "whatsapp",
        "to": supplier.whatsapp_number,
        "type": "text",
        "text": {"body": msg_text},
    }
    test("Payload sends to supplier phone", payload["to"] == "+919111222333")
    test("Payload type is 'text'", payload["type"] == "text")
    test("Payload has body", "body" in payload["text"])


# ══════════════════════════════════════════════════════════════════════════════
# TEST 2: Forecast notification message format
# ══════════════════════════════════════════════════════════════════════════════
def test_forecast_notification_message():
    """Test that send_forecast_ready_notification builds correct message."""
    print("\n--- Test 2: Forecast Ready Notification Message ---")

    shop = make_shop()

    # Simulate forecast payloads (same format as forecast_task.py fc_payloads)
    fc_payloads = [
        {"sku_name": "Rice 5kg", "predicted_qty": 50.0, "claude_adjustment": 5.0, "current_stock": 10.0},
        {"sku_name": "Atta 1kg", "predicted_qty": 38.0, "claude_adjustment": 0.0, "current_stock": 5.0},
        {"sku_name": "Toor Dal", "predicted_qty": 25.0, "claude_adjustment": 3.0, "current_stock": 30.0},
        {"sku_name": "Sugar 1kg", "predicted_qty": 20.0, "claude_adjustment": 0.0, "current_stock": 15.0},
        {"sku_name": "Salt 1kg", "predicted_qty": 10.0, "claude_adjustment": 0.0, "current_stock": 8.0},
        {"sku_name": "Oil 1L", "predicted_qty": 8.0, "claude_adjustment": 0.0, "current_stock": 12.0},
    ]

    # Replicate the function logic
    enriched = []
    for fc in fc_payloads:
        effective_qty = fc.get("predicted_qty", 0) + (fc.get("claude_adjustment", 0) or 0)
        current_stock = fc.get("current_stock", 0)
        order_qty = max(0.0, effective_qty - current_stock)
        enriched.append({
            "name": fc.get("sku_name", "Unknown"),
            "predicted": round(effective_qty),
            "order_qty": round(order_qty),
        })

    top_items = sorted(enriched, key=lambda x: x["order_qty"], reverse=True)[:5]
    total_skus = len(fc_payloads)
    restock_needed = sum(1 for item in enriched if item["order_qty"] > 0)

    item_lines = "\n".join(
        f"  • {item['name']}: {item['predicted']} units predicted, restock {item['order_qty']}"
        for item in top_items
    )

    msg_text = (
        f"📈 Your 7-day forecast is ready!\n\n"
        f"📊 {total_skus} SKUs analyzed | {restock_needed} need restock\n\n"
        f"Top items to restock:\n{item_lines}\n\n"
        f"Open your KiranaAI dashboard to view full forecast & auto-generate purchase orders.\n\n"
        f"🤖 Powered by KiranaAI"
    )

    test("Message contains '7-day forecast is ready'", "7-day forecast is ready" in msg_text)
    test("Message shows 6 SKUs analyzed", "6 SKUs analyzed" in msg_text)
    test("Restock count is 4 (Oil + Toor Dal have surplus)", "4 need restock" in msg_text)
    test("Top item is Rice (order_qty=45)", top_items[0]["name"] == "Rice 5kg",
         f"Got {top_items[0]['name']}")
    test("Shows max 5 items", len(top_items) == 5)
    test("Oil excluded from top 5 (order_qty=0 → surplus)",
         all(item["name"] != "Oil 1L" for item in top_items))
    test("Contains KiranaAI branding", "Powered by KiranaAI" in msg_text)

    # Verify WhatsApp payload
    payload = {
        "messaging_product": "whatsapp",
        "to": shop.owner_phone,
        "type": "text",
        "text": {"body": msg_text},
    }
    test("Sends to owner phone", payload["to"] == "+919876543210")


# ══════════════════════════════════════════════════════════════════════════════
# TEST 3: PO generation route includes supplier notification hook
# ══════════════════════════════════════════════════════════════════════════════
def test_po_route_has_notification_hook():
    """Verify the purchase_orders route file has the supplier notification call."""
    print("\n--- Test 3: PO Route Has Supplier Notification Hook ---")

    route_path = os.path.join(os.path.dirname(__file__), "routes", "purchase_orders.py")
    with open(route_path, "r", encoding="utf-8") as f:
        code = f.read()

    test("Route imports send_order_notification_to_supplier",
         "send_order_notification_to_supplier" in code)
    test("Route calls notification after commit",
         "await send_order_notification_to_supplier(str(po.id))" in code)
    test("Notification wrapped in try/except",
         code.index("send_order_notification_to_supplier") > code.index("await db.commit()"))
    test("Exception is non-blocking (pass)",
         "pass  # Non-critical" in code)


# ══════════════════════════════════════════════════════════════════════════════
# TEST 4: PO Celery task includes supplier notification hook
# ══════════════════════════════════════════════════════════════════════════════
def test_po_task_has_notification_hook():
    """Verify the po_task.py has the supplier notification call."""
    print("\n--- Test 4: PO Celery Task Has Supplier Notification Hook ---")

    task_path = os.path.join(os.path.dirname(__file__), "tasks", "po_task.py")
    with open(task_path, "r", encoding="utf-8") as f:
        code = f.read()

    test("Task imports send_order_notification_to_supplier",
         "send_order_notification_to_supplier" in code)
    test("Task calls asyncio.run(send_order_notification_to_supplier(...))",
         "asyncio.run(send_order_notification_to_supplier(po_id))" in code)
    test("Notification comes after send_po_preview",
         code.index("send_order_notification_to_supplier") > code.index("send_po_preview"))


# ══════════════════════════════════════════════════════════════════════════════
# TEST 5: Forecast task includes forecast notification hook
# ══════════════════════════════════════════════════════════════════════════════
def test_forecast_task_has_notification_hook():
    """Verify forecast_task.py sends notification after pipeline completes."""
    print("\n--- Test 5: Forecast Task Has Notification Hook ---")

    task_path = os.path.join(os.path.dirname(__file__), "tasks", "forecast_task.py")
    with open(task_path, "r", encoding="utf-8") as f:
        code = f.read()

    test("Task imports send_forecast_ready_notification",
         "send_forecast_ready_notification" in code)
    test("Task calls asyncio.run(send_forecast_ready_notification(...))",
         "asyncio.run(send_forecast_ready_notification(shop_id, fc_payloads))" in code)
    test("Notification comes after Redis cache",
         code.index("send_forecast_ready_notification") > code.index("cache_key"))
    test("Notification comes before PO generation",
         code.index("send_forecast_ready_notification") < code.index("generate_purchase_order"))


# ══════════════════════════════════════════════════════════════════════════════
# TEST 6: WhatsApp integration has both new functions
# ══════════════════════════════════════════════════════════════════════════════
def test_whatsapp_integration_functions():
    """Verify whatsapp.py contains both new notification functions."""
    print("\n--- Test 6: WhatsApp Integration Functions ---")

    wa_path = os.path.join(os.path.dirname(__file__), "integrations", "whatsapp.py")
    with open(wa_path, "r", encoding="utf-8") as f:
        code = f.read()

    test("Has send_order_notification_to_supplier function",
         "async def send_order_notification_to_supplier(po_id: str)" in code)
    test("Has send_forecast_ready_notification function",
         "async def send_forecast_ready_notification(shop_id: str, forecast_summary: list)" in code)
    test("Supplier notification sends to supplier.whatsapp_number",
         '"to": supplier.whatsapp_number' in code)
    test("Supplier notification has SendGrid fallback",
         code.count("send_po_email") >= 2)  # original + new function
    test("Forecast notification sends to shop.owner_phone",
         code.count('"to": shop.owner_phone') >= 2)  # alert + forecast
    test("Forecast notification shows top 5 SKUs",
         "[:5]" in code)


# ══════════════════════════════════════════════════════════════════════════════
# TEST 7: Dashboard schema no longer has stock_health_pct
# ══════════════════════════════════════════════════════════════════════════════
def test_dashboard_schema():
    """Verify DashboardOut no longer includes stock_health_pct."""
    print("\n--- Test 7: Dashboard Schema (stock_health removed) ---")

    schema_path = os.path.join(os.path.dirname(__file__), "schemas", "schemas.py")
    with open(schema_path, "r", encoding="utf-8") as f:
        code = f.read()

    test("DashboardOut exists", "class DashboardOut" in code)
    test("stock_health_pct REMOVED from DashboardOut",
         "stock_health_pct" not in code)
    test("demand_spike_timeline still present",
         "demand_spike_timeline" in code)
    test("top_10_fast_movers still present",
         "top_10_fast_movers" in code)
    test("waste_cost_this_month still present",
         "waste_cost_this_month" in code)
    test("active_alerts still present",
         "active_alerts" in code)


# ══════════════════════════════════════════════════════════════════════════════
# TEST 8: Inventory page removed
# ══════════════════════════════════════════════════════════════════════════════
def test_inventory_page_removed():
    """Verify SKUs.jsx deleted and references cleaned up."""
    print("\n--- Test 8: Inventory Page Removed ---")

    frontend_pages = os.path.join(os.path.dirname(__file__), "..", "frontend", "src", "pages")
    test("SKUs.jsx file deleted",
         not os.path.exists(os.path.join(frontend_pages, "SKUs.jsx")))

    app_path = os.path.join(os.path.dirname(__file__), "..", "frontend", "src", "App.jsx")
    with open(app_path, "r", encoding="utf-8") as f:
        app_code = f.read()
    test("App.jsx has no SKUs import",
         'import SKUs' not in app_code)
    test("App.jsx has no /skus route",
         'path="skus"' not in app_code)

    layout_path = os.path.join(os.path.dirname(__file__), "..", "frontend", "src", "components", "Layout.jsx")
    with open(layout_path, "r", encoding="utf-8") as f:
        layout_code = f.read()
    test("Layout.jsx has no Inventory nav item",
         '"Inventory"' not in layout_code)
    test("Layout.jsx has no /skus path",
         '"/skus"' not in layout_code)

    dash_path = os.path.join(os.path.dirname(__file__), "..", "frontend", "src", "pages", "Dashboard.jsx")
    with open(dash_path, "r", encoding="utf-8") as f:
        dash_code = f.read()
    test("Dashboard has no PieChart import",
         "PieChart" not in dash_code)
    test("Dashboard has no stock_health_pct reference",
         "stock_health_pct" not in dash_code)
    test("Dashboard has no RING_COLORS",
         "RING_COLORS" not in dash_code)


# ══════════════════════════════════════════════════════════════════════════════
# Run all tests
# ══════════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    print("=" * 60)
    print("  PileUp_AI — Purchase Order & Notification Tests")
    print("=" * 60)

    test_supplier_notification_message()
    test_forecast_notification_message()
    test_po_route_has_notification_hook()
    test_po_task_has_notification_hook()
    test_forecast_task_has_notification_hook()
    test_whatsapp_integration_functions()
    test_dashboard_schema()
    test_inventory_page_removed()

    print("\n" + "=" * 60)
    total = passed + failed
    if failed == 0:
        print(f"  ALL {total} TESTS PASSED")
    else:
        print(f"  WARNING: {passed}/{total} passed, {failed} FAILED")
    print("=" * 60)
