import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from starlette.staticfiles import StaticFiles

from app.core.config import get_settings
from app.core.deps import limiter
from app.core.errors import register_error_handlers
from app.routers import (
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


# Security headers middleware (§17.1)
class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Any) -> Response:
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["X-Frame-Options"] = "DENY"
        return response


app.add_middleware(SecurityHeadersMiddleware)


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
