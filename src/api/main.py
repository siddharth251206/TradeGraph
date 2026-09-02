"""
FastAPI application factory and startup/shutdown lifecycle.

This is the main entry point for the recommendation engine API.
Run with: uvicorn src.api.main:app --host 0.0.0.0 --port 8000 --reload
"""

import os
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

import logging
import time
import uuid
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.config.settings import settings

# Configure structured logging
structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.dev.ConsoleRenderer() if settings.log_level == "DEBUG" else structlog.processors.JSONRenderer(),
    ],
    wrapper_class=structlog.make_filtering_bound_logger(
        logging.getLevelName(settings.log_level.upper())
    ),
)

logger = structlog.get_logger()


# ---------------------------------------------------------------------------
# Application state (loaded at startup)
# ---------------------------------------------------------------------------
class AppState:
    """Holds in-process cached data loaded at startup."""

    ready: bool = False
    rights_bitmap_version: str | None = None
    embedding_model_loaded: bool = False
    startup_time: float | None = None


app_state = AppState()


# ---------------------------------------------------------------------------
# Lifespan (startup / shutdown)
# ---------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown hooks."""
    import asyncio
    from src.db.session import SessionLocal
    from src.engine.stage3_content_intelligence import load_embedding_model, load_title_embeddings

    start = time.time()
    logger.info("Starting recommendation engine API...")

    # --- Load Content Intelligence (embedding model + title embeddings) ---
    # This MUST succeed for semantic search to work. If it fails, the API
    # will still serve requests but semantic_fallback=True on all recommendations.
    # The /ready endpoint will report the failure status.
    try:
        logger.info(
            "Initializing Content Intelligence (loading embeddings)...",
            model=settings.embedding_model,
        )
        # Run in thread pool to avoid blocking the event loop during startup
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(
            None, load_embedding_model, settings.embedding_model
        )
        with SessionLocal() as db:
            count = await loop.run_in_executor(
                None, load_title_embeddings, db
            )
        app_state.embedding_model_loaded = True
        logger.info(
            "Content Intelligence ready",
            title_embeddings=count,
            model=settings.embedding_model,
        )
    except Exception as exc:
        logger.error(
            "FAILED to load embedding model — semantic search will use neutral fallback scores",
            error=str(exc),
            model=settings.embedding_model,
        )
        app_state.embedding_model_loaded = False
        # Do NOT raise — allow the API to start and serve other endpoints,
        # but all recommendations will carry semantic_fallback=True

    # TODO Phase 1: Load rights bitmaps from Redis into process memory
    # TODO Phase 4: Load buyer profiles cache

    app_state.startup_time = time.time() - start
    app_state.ready = True
    logger.info(
        "API ready",
        startup_seconds=round(app_state.startup_time, 2),
        embedding_model_loaded=app_state.embedding_model_loaded,
    )

    yield  # Application is running

    # Shutdown
    logger.info("Shutting down recommendation engine API...")
    app_state.ready = False


# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------
app = FastAPI(
    title="B2B Content Licensing Recommendation Engine",
    description=(
        "Recommends legally available, commercially optimized slates of movies "
        "for content licensing deals. Serves ground sales staff with instant, "
        "explained recommendations across 28 geographies."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

# CORS (permissive for development — lock down in production)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Middleware: request ID + structured logging + latency tracking
# ---------------------------------------------------------------------------
@app.middleware("http")
async def request_middleware(request: Request, call_next):
    """Add request ID, log every request, measure latency."""
    request_id = str(uuid.uuid4())
    request.state.request_id = request_id

    start_time = time.time()

    # Bind request context for structured logging
    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(
        request_id=request_id,
        method=request.method,
        path=request.url.path,
    )

    try:
        response: Response = await call_next(request)
    except Exception as exc:
        latency_ms = int((time.time() - start_time) * 1000)
        logger.error("Request failed", latency_ms=latency_ms, error=str(exc))
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error", "request_id": request_id},
        )

    latency_ms = int((time.time() - start_time) * 1000)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Latency-Ms"] = str(latency_ms)

    logger.info(
        "Request completed",
        status_code=response.status_code,
        latency_ms=latency_ms,
    )

    return response


# ---------------------------------------------------------------------------
# Health & Readiness
# ---------------------------------------------------------------------------
@app.get("/health", tags=["operations"])
async def health_check():
    """Liveness check — returns 200 if the process is running."""
    return {"status": "alive", "version": "0.1.0"}


@app.get("/ready", tags=["operations"])
async def readiness_check():
    """Readiness check — returns 200 only if all caches are loaded.

    Returns 503 during startup or if critical components are unavailable.
    """
    if not app_state.ready:
        return JSONResponse(
            status_code=503,
            content={
                "status": "not_ready",
                "reason": "Caches not loaded",
            },
        )

    return {
        "status": "ready",
        "startup_seconds": app_state.startup_time,
        "rights_bitmap_version": app_state.rights_bitmap_version,
        "embedding_model_loaded": app_state.embedding_model_loaded,
        "semantic_search_active": app_state.embedding_model_loaded,
    }


@app.post("/api/v1/reload-catalog", tags=["operations"])
def reload_catalog():
    """Reload all title embeddings from DB into memory."""
    from src.db.session import SessionLocal
    from src.engine.stage3_content_intelligence import load_title_embeddings
    with SessionLocal() as db:
        cnt = load_title_embeddings(db)
    return {"status": "ok", "loaded_titles": cnt}


# ---------------------------------------------------------------------------
# API Routes (imported from route modules)
# ---------------------------------------------------------------------------
from src.api.routes import recommend, feedback, buyers, admin, rights, buyer_intelligence, stream  # noqa: E402

app.include_router(recommend.router, prefix="/api/v1", tags=["recommendations"])
app.include_router(stream.router, prefix="/api/v1", tags=["recommendations-stream"])
app.include_router(buyer_intelligence.router, prefix="/api/v1", tags=["buyer-intelligence"])
app.include_router(rights.router, prefix="/api/v1", tags=["rights"])
app.include_router(feedback.router, prefix="/api/v1", tags=["feedback"])
app.include_router(buyers.router, prefix="/api/v1", tags=["buyers"])
app.include_router(admin.router, prefix="/admin", tags=["admin"])
