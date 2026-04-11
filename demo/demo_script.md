# KiranaAI — Judge Demo Script

## Overview
KiranaAI is an autonomous AI-powered inventory and purchase order system for kirana shop owners in India and emerging markets.

---

## Step 1: Login (30 seconds)

1. Open `http://localhost:5173`
2. Select language: **English** / **हिंदी** / **தமிழ்**
3. Enter phone number → receive OTP → login via Clerk

**Screenshot placeholder**: `[login_screen.png]`

---

## Step 2: Onboarding (2 minutes)

### Step 2a — Shop Details
- Shop name: **Lakshmi Kirana Store**
- City: **Chennai**
- WhatsApp: **+91 98765 43210**

### Step 2b — Suppliers
- Add: **SRM Wholesale** | WhatsApp: +91 98700 00001 | Items: rice, dal, sugar, oil
- Add: **Krishnan Distributors** | WhatsApp: +91 98700 00002 | Items: Parle-G, Maggi, biscuits

### Step 2c — Sales Data
- Switch to **CSV** tab
- Drag and drop `demo/sample_sales.csv`
- Observe: **~3,800+ rows imported** in 2–3 seconds
- Row-level errors shown for any unmatched SKUs

**Screenshot placeholder**: `[onboarding_csv_upload.png]`

---

## Step 3: Dashboard (30 seconds)

Navigate to `/dashboard`:

- **Stock Health Ring**: shows ~60% healthy, ~25% low, ~15% critical
- **7-Day Demand Chart**: bar chart with top SKU predictions for the coming week
- **Top Fast Movers**: rice, atta, Parle-G lead the list
- **Waste Cost**: ₹ estimate from near-expiry + dead stock
- **Active Alerts**: e.g., "Maaza stock below reorder point"

**Screenshot placeholder**: `[dashboard_overview.png]`

---

## Step 4: Forecast (45 seconds)

Navigate to `/forecast`:

1. Table shows all 20 SKUs with:
   - Current stock
   - Prophet-predicted demand (7-day)
   - **Claude adjustment** (green ▲ or red ▼ with reason)
   - Editable order quantity
   - Confidence %
2. Notice: **Pongal** items (rice, jaggery) show ▲ boost with reason
3. Override order qty for `oil`: change 45 → 60
4. Tap **"Generate Purchase Order"** button

**Screenshot placeholder**: `[forecast_with_claude_reasoning.png]`

---

## Step 5: Purchase Orders (30 seconds)

Navigate to `/purchase-orders`:

1. Two draft POs appear (one per supplier group)
2. Expand **SRM Wholesale PO** → see line items
3. Tap **"Confirm & Send"**
4. WhatsApp message sent to shop owner's phone (preview button)
5. WhatsApp message sent to supplier
6. Status changes: `draft` → `confirmed` → `sent`

**Screenshot placeholder**: `[po_confirm_screen.png]`

---

## Step 6: WhatsApp Flow (live demo — 60 seconds)

1. On owner phone: receive WhatsApp with PO summary + **[Confirm ✓]** button
2. Tap **Confirm ✓** → webhook received by backend
3. PO status auto-updates to `sent`
4. Supplier receives their WhatsApp with line items + delivery date

**Screenshot placeholder**: `[whatsapp_confirm_flow.png]`

---

## Step 7: Alerts (15 seconds)

Back on Dashboard:
- Show **Alert cards** for low stock (amber) and near-expiry (orange)
- Tap resolve → alert disappears in real time

---

## Total Demo Time: ~5 minutes
