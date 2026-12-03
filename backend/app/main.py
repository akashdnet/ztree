import logging
import os
import time
import uuid
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from starlette.staticfiles import StaticFiles

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.core.deps import limiter
from app.core.errors import register_error_handlers
from app.core.logging_config import configure_logging
from app.routers import (
    activity,
    auth,
    backup,
    decision,
    feed,
    graph,
    group_links,
    groups,
    institutions,
    intel,
    locations,
    notes,
    persons,
    predictions,
    relation_types,
    relationships,
    search,
    suggestions,
    sync,
)
from app.services.activity import classify_http_mutation, record_activity

configure_logging()
settings = get_settings()

app = FastAPI(
    title="Personal Graph API",
    version="0.1.0",
    docs_url="/docs" if settings.ENABLE_DOCS else None,
    redoc_url="/redoc" if settings.ENABLE_DOCS else None,
)

# Attach SlowAPI limiter
app.state.limiter = limiter

# Register uniform error handlers (§3.3)
register_error_handlers(app)

# Include routers
app.include_router(auth.router)
app.include_router(auth.router, prefix="/api/v1")
app.include_router(locations.router)
app.include_router(locations.router, prefix="/api/v1")
app.include_router(relation_types.router)
app.include_router(relation_types.router, prefix="/api/v1")
app.include_router(search.router)
app.include_router(search.router, prefix="/api/v1")
app.include_router(persons.router)
app.include_router(persons.router, prefix="/api/v1")
app.include_router(institutions.router)
app.include_router(institutions.router, prefix="/api/v1")
app.include_router(relationships.router)
app.include_router(relationships.router, prefix="/api/v1")
app.include_router(groups.router)
app.include_router(groups.router, prefix="/api/v1")
app.include_router(group_links.router)
app.include_router(group_links.router, prefix="/api/v1")
app.include_router(notes.router)
app.include_router(notes.router, prefix="/api/v1")
app.include_router(feed.router)
app.include_router(feed.router, prefix="/api/v1")
app.include_router(graph.router)
app.include_router(graph.router, prefix="/api/v1")
app.include_router(suggestions.router)
app.include_router(suggestions.router, prefix="/api/v1")
app.include_router(predictions.router)
app.include_router(predictions.router, prefix="/api/v1")
app.include_router(intel.router)
app.include_router(intel.router, prefix="/api/v1")
app.include_router(decision.router)
app.include_router(decision.router, prefix="/api/v1")
app.include_router(backup.router)
app.include_router(backup.router, prefix="/api/v1")
app.include_router(sync.router)
app.include_router(sync.router, prefix="/api/v1")
app.include_router(activity.router)
app.include_router(activity.router, prefix="/api/v1")

# Mount local media directory for avatars/photos (§3.6)
local_media_dir = Path(settings.LOCAL_STORAGE_DIR).resolve()
local_media_dir.mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=str(local_media_dir)), name="media")

# CORS setup
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list if settings.cors_origins_list else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


logger = logging.getLogger("personal_graph.api")


# Request ID & Safe Logging Middleware (§17.1)
class RequestIdAndLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Any) -> Response:
        req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = req_id
        start_time = time.perf_counter()

        response = await call_next(request)

        duration_ms = (time.perf_counter() - start_time) * 1000
        response.headers["X-Request-ID"] = req_id

        # Safe scrubbed audit logging: never logs authorization, passwords, phones, or note bodies
        logger.info(
            "request_id=%s method=%s path=%s status=%d duration_ms=%.2f",
            req_id,
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
        )

        # Persist database activity log for successful mutations
        if 200 <= response.status_code < 300:
            classified = classify_http_mutation(request.method, request.url.path)
            if classified:
                action, entity_type, entity_id, summary = classified
                db = SessionLocal()
                try:
                    record_activity(
                        db=db,
                        action=action,
                        entity_type=entity_type,
                        entity_id=entity_id,
                        summary=summary,
                        request_id=req_id,
                        meta={
                            "method": request.method,
                            "path": request.url.path,
                            "status_code": response.status_code,
                            "duration_ms": round(duration_ms, 2),
                        },
                    )
                except Exception:
                    db.rollback()
                    logger.debug("Activity log skipped or failed for %s", request.url.path)
                finally:
                    db.close()

        return response


# Security headers middleware (§17.1)
class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Any) -> Response:
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none';"
        return response


app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RequestIdAndLoggingMiddleware)


@app.get("/health", tags=["Ops"])
@app.get("/api/v1/health", tags=["Ops"])
def health_check() -> dict[str, str]:
    db_status = "connected"
    db_url = os.getenv("DATABASE_URL", "postgresql://postgres:admin@localhost:5432/pg")
    try:
        import psycopg

        # Quick connection ping test
        with psycopg.connect(db_url, connect_timeout=2) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1;")
                cur.fetchone()
    except Exception:
        db_status = "disconnected"

    return {
        "status": "ok",
        "db": db_status,
        "version": "0.1.0",
    }
