# 🛒 KiranaAI

> Autonomous AI-powered inventory & purchase order system for kirana shops.

[![Python](https://img.shields.io/badge/FastAPI-0.111-009688?logo=fastapi)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18-61DAFB?logo=react)](https://react.dev)
[![Prophet](https://img.shields.io/badge/Meta_Prophet-1.1.5-blue)](https://facebook.github.io/prophet)
[![Claude](https://img.shields.io/badge/Claude-Sonnet--4-orange)](https://anthropic.com)

---

## Features

- 📈 **AI Demand Forecasting** — Facebook Prophet + weather regressors + 30+ Indian festival holidays
- 🤖 **Claude Reasoning** — Cultural/seasonal demand adjustment with plain-language explanations
- 📦 **Autonomous POs** — Auto-generate purchase orders grouped by supplier, confirmed via WhatsApp
- 💬 **WhatsApp-First** — PO preview → owner confirms → supplier receives — all via WhatsApp
- 📸 **OCR Ledger** — Photo your handwritten sales ledger → Google Vision + Claude → structured data
- ⚠️ **Smart Alerts** — Low stock, near-expiry, dead stock — daily scan + WhatsApp push
- 🌍 **Multi-market** — India, Nigeria, Kenya, Southeast Asia festival calendars
- 📱 **PWA** — Works offline on Android 4G, one-thumb navigation

---

## Repo Structure

```
KiranaAi/
├── frontend/          ← React 18 + Vite + Tailwind + shadcn/ui + Zustand + Clerk
├── backend/
│   ├── main.py        ← FastAPI entrypoint
│   ├── routes/        ← 9 route modules
│   ├── models/        ← SQLAlchemy ORM models
│   ├── schemas/       ← Pydantic schemas
│   ├── ml/            ← Prophet, Claude, weather, festivals
│   ├── tasks/         ← Celery: forecast, PO, alerts, scheduler
│   ├── integrations/  ← WhatsApp, OCR, SendGrid, POS sync
│   └── migrations/    ← Alembic migrations
├── data/festivals/    ← india.json, nigeria.json, kenya.json, sea.json
├── demo/              ← sample_sales.csv, demo_script.md, judge_notes.md
├── docker-compose.yml
└── .env.example
```

---

## Quick Start (Local)

### 1. Clone & Configure

```bash
git clone https://github.com/yourorg/kiranaai.git
cd kiranaai
cp .env.example .env
# Edit .env with your actual API keys
```

### 2. Start Infrastructure

```bash
docker-compose up -d postgres redis
```

### 3. Run Database Migrations

```bash
# Install psycopg2 for Alembic (sync driver)
pip install psycopg2-binary alembic

cd backend
alembic upgrade head
```

### 4. Start Backend

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

### 5. Start Celery Worker

```bash
cd backend
celery -A tasks worker --loglevel=info --concurrency=4
```

### 6. Start Frontend

```bash
cd frontend
npm install
npm run dev
# Opens at http://localhost:5173
```

### 7. (Optional) Expose via ngrok for WhatsApp webhooks

```bash
ngrok http 8000
# Add ngrok URL to Meta WhatsApp Webhook settings:
# https://<ngrok>.ngrok.io/api/v1/webhooks/whatsapp
```

---

## Docker (Full Stack)

```bash
cp .env.example .env  # fill in your keys
docker-compose up --build
```

Services:
- `http://localhost:5173` — Frontend PWA
- `http://localhost:8000` — FastAPI backend
- `http://localhost:8000/docs` — Swagger UI

---

## Environment Variables

See [.env.example](.env.example) for all 14 variables:

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | PostgreSQL connection (asyncpg) |
| `REDIS_URL` | Redis for Celery + caching |
| `CLERK_SECRET_KEY` | Clerk backend JWT verification |
| `CLERK_PUBLISHABLE_KEY` | Clerk frontend |
| `ANTHROPIC_API_KEY` | Claude Sonnet demand reasoning |
| `OPENWEATHERMAP_KEY` | 7-day weather forecast |
| `META_WHATSAPP_TOKEN` | WhatsApp Cloud API |
| `META_PHONE_NUMBER_ID` | WhatsApp sender ID |
| `SENDGRID_API_KEY` | Email fallback |
| `GOOGLE_VISION_KEY` | OCR text extraction |
| `SUPABASE_URL` | Real-time subscriptions |
| `SUPABASE_SERVICE_KEY` | Supabase server key |
| `SENTRY_DSN` | Error monitoring |
| `APP_TIMEZONE` | Default scheduler timezone |

---

## API Reference

Full Swagger docs available at `http://localhost:8000/docs`

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/shops` | Create shop |
| GET | `/api/v1/shops/{id}/dashboard` | Dashboard data |
| POST | `/api/v1/sales/upload` | CSV sales upload |
| GET | `/api/v1/forecasts/{shop_id}/latest` | Latest forecast |
| POST | `/api/v1/purchase-orders/generate` | Generate POs |
| POST | `/api/v1/purchase-orders/{id}/confirm` | Confirm PO |
| POST | `/api/v1/webhooks/whatsapp` | WhatsApp webhook |
| POST | `/api/v1/ocr/upload` | Ledger photo OCR |

---

## Demo

See [`demo/demo_script.md`](demo/demo_script.md) for a full judge walkthrough.
Sample data: [`demo/sample_sales.csv`](demo/sample_sales.csv) — 3,820 rows, 6 months, 20 SKUs.

---

## License

MIT © 2025 KiranaAI
