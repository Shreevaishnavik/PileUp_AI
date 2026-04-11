# KiranaAI — Judge / Evaluator Notes

## Problem Statement

Over 12 million kirana shops in India operate entirely on pen-and-paper or basic POS systems. They:
- Over-stock perishables → waste ₹3,000–₹8,000/month
- Under-stock fast movers → lose ₹5,000–₹15,000/month in revenue
- Manually WhatsApp suppliers every week with handwritten POs

**KiranaAI** reduces this waste by 40–60% through AI-powered demand forecasting and autonomous purchase ordering.

---

## Technical Architecture

```
React PWA (Vite + Tailwind + Clerk)
        ↕  REST / WebSocket
FastAPI (Async, Clerk JWT, RLS)
        ↕
PostgreSQL 15     Redis         Celery Workers
(RLS per shop_id) (Cache/Queue) (Prophet | Claude | Alerts)
        ↕
Prophet ML  →  Claude Sonnet  →  WhatsApp Cloud API
Weather API →  Festival Data  →  SendGrid (fallback)
Google Vision → OCR → Sales ingestion
```

## Key Technical Differentiators

| Feature | Approach |
|---|---|
| Demand forecasting | Prophet + weather regressors + festival holidays |
| AI reasoning | Claude Sonnet for cultural/seasonal demand adjustment |
| Multi-tenant isolation | PostgreSQL Row-Level Security (RLS) on all tables |
| WhatsApp PO flow | Meta Cloud API → webhook → confirm → send to supplier |
| OCR ledger digitization | Google Vision → Claude → structured JSON |
| Offline capability | PWA service worker caches dashboard reads |
| Real-time alerts | Celery daily scan + WhatsApp push notifications |

## Market

- **India**: 12M+ kirana shops, growing e-grocery infrastructure
- **Nigeria**: 2M+ micro-retailers (Shoprite SME tier)
- **Kenya**: 1M+ dukas (Kenyan kirana equivalent)
- **SEA**: 3M+ warung/sari-sari stores (Indonesia, Philippines)

## Revenue Model

- SaaS: ₹299–₹999/month per shop
- PO volume commission: 0.3% of GMV processed
- Premium: Multi-shop franchise management at ₹2,999/month

## Demo Data

- `demo/sample_sales.csv`: 6 months of realistic data, 20 SKUs, Tamil Nadu kirana
- Pongal surge in Jan, Diwali surge in Oct, summer cold drink spike (Mar–Apr)
