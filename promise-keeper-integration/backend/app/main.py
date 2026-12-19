from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, text

from app import models  # noqa: F401
from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.security import limiter, require_admin
from app.database import SessionLocal, engine
from app.routes import (
    ai_support,
    audit,
    auth,
    commitments,
    customers,
    lessons,
    memories,
    operations,
    orders,
    promise_memory,
    promise_tracking,
    recommendations,
    refunds,
    resolutions,
    tickets,
)
from app.services.groq_service import close_groq_client
from app.services.hindsight_service import close_hindsight_client
from app.services.migrations import run_migrations
from app.services.seed import seed_demo


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    run_migrations(engine)

    if settings.seed_demo_data:
        db = SessionLocal()
        try:
            seed_demo(db)
        finally:
            db.close()

    yield

    close_groq_client()
    close_hindsight_client()
    engine.dispose()


settings = get_settings()

app = FastAPI(
    title="PromiseKeeper AI",
    description="Unified AI-powered customer support platform with customer memory and commitment verification.",
    version="1.0.0",
    lifespan=lifespan,
)

app.state.limiter = limiter
register_exception_handlers(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


# ==========================================
# GENERAL & HEALTH ENDPOINTS
# ==========================================

@app.get("/", tags=["General"])
def home():
    return {"message": "PromiseKeeper AI Backend Running", "status": "success"}


@app.get("/health", tags=["General"])
def health():
    return {"status": "healthy", "application": "PromiseKeeper AI"}


@app.get("/api/v1/health", tags=["General"])
def health_v1():
    cfg = get_settings()
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        database_status = "connected"
    except Exception:
        database_status = "unavailable"
    return {
        "status": "healthy" if database_status == "connected" else "degraded",
        "database": database_status,
        "demo_seed": "enabled" if cfg.seed_demo_data else "disabled",
        "ai": "configured" if cfg.ai_configured else "not_configured",
        "hindsight": "configured" if cfg.hindsight_configured else "not_configured",
    }


@app.get("/health/database", tags=["Database"])
def database_health(user: models.User = Depends(require_admin)):
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {"status": "connected", "database": "available"}
    except Exception:
        raise HTTPException(status_code=503, detail="Database unavailable")


@app.get("/database/tables", tags=["Database"])
def database_tables(user: models.User = Depends(require_admin)):
    inspector = inspect(engine)
    tables = inspector.get_table_names()
    return {"tables": tables, "total_tables": len(tables)}


# ==========================================
# CANONICAL /api/v1/* ROUTERS
# ==========================================

app.include_router(auth.router, prefix="/api/v1/auth", tags=["Auth"])
app.include_router(customers.router_v1, prefix="/api/v1/customers", tags=["Customers (v1)"])
app.include_router(orders.router_v1, prefix="/api/v1/orders", tags=["Orders (v1)"])
app.include_router(refunds.router, prefix="/api/v1/refunds", tags=["Refunds (v1)"])
app.include_router(tickets.router_v1, prefix="/api/v1/tickets", tags=["Tickets (v1)"])
app.include_router(commitments.router_v1, prefix="/api/v1/commitments", tags=["Commitments (v1)"])
app.include_router(memories.router_v1, prefix="/api/v1/memories", tags=["Memories (v1)"])
app.include_router(lessons.router_v1, prefix="/api/v1/lessons", tags=["Lessons (v1)"])
app.include_router(resolutions.router, prefix="/api/v1/resolutions", tags=["Resolutions (v1)"])
app.include_router(audit.router, prefix="/api/v1/audit", tags=["Audit Trail (v1)"])
app.include_router(recommendations.router_v1, prefix="/api/v1/recommendations", tags=["Recommendations (v1)"])
app.include_router(ai_support.router, prefix="/api/v1/ai", tags=["AI Support (v1)"])
app.include_router(operations.router_v1, prefix="/api/v1", tags=["Operations & Settings (v1)"])

# ==========================================
# COMPATIBILITY /api/* & PROMISE/MEMORY ROUTERS
# ==========================================

app.include_router(customers.router, prefix="/api/customers", tags=["Customers"])
app.include_router(orders.router, prefix="/api/orders", tags=["Orders"])
app.include_router(refunds.router, prefix="/api/refunds", tags=["Refunds"])
app.include_router(tickets.router, prefix="/api/tickets", tags=["Tickets"])
app.include_router(commitments.router, prefix="/api/commitments", tags=["Commitments"])
app.include_router(resolutions.router, prefix="/api/resolutions", tags=["Resolutions"])
app.include_router(audit.router, prefix="/api/audit", tags=["Audit Trail"])
app.include_router(ai_support.router, prefix="/api/ai", tags=["AI Support"])
app.include_router(promise_memory.router, tags=["Promise Memory"])
app.include_router(promise_tracking.router, tags=["Promise Tracking"])
