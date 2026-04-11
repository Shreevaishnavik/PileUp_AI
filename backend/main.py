import os
import sentry_sdk
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sentry_sdk.integrations.fastapi import FastApiIntegration
from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration

from routes import auth, shops, suppliers, skus, sales, forecasts, purchase_orders, webhooks, alerts, ocr
from tasks.scheduler import start_scheduler

# ── Sentry ─────────────────────────────────────────────────────────────────────
_sentry_dsn = os.getenv("SENTRY_DSN", "")
if _sentry_dsn.startswith("https://"):
    sentry_sdk.init(
        dsn=_sentry_dsn,
        integrations=[FastApiIntegration(), SqlalchemyIntegration()],
        traces_sample_rate=0.2,
        profiles_sample_rate=0.1,
    )

# ── Lifespan ───────────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Start APScheduler with dynamic per-shop schedules
    scheduler = start_scheduler()
    yield
    scheduler.shutdown(wait=False)


# ── App ────────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="PileUp AI API",
    description="Autonomous AI inventory & purchase order system for local shops",
    version="1.0.0",
    lifespan=lifespan,
)

# ── CORS ───────────────────────────────────────────────────────────────────────
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_ORIGIN, "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ────────────────────────────────────────────────────────────────────
PREFIX = "/api/v1"

app.include_router(auth.router,            prefix=PREFIX)
app.include_router(shops.router,           prefix=PREFIX)
app.include_router(suppliers.router,       prefix=PREFIX)
app.include_router(skus.router,            prefix=PREFIX)
app.include_router(sales.router,           prefix=PREFIX)
app.include_router(forecasts.router,       prefix=PREFIX)
app.include_router(purchase_orders.router, prefix=PREFIX)
app.include_router(webhooks.router,        prefix=PREFIX)
app.include_router(alerts.router,          prefix=PREFIX)
app.include_router(ocr.router,             prefix=PREFIX)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "PileUp AI"}
