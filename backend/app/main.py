import os
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.config import get_settings
from app.core.deps import limiter
from app.core.errors import register_error_handlers
from app.routers import auth, locations, relation_types, search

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
