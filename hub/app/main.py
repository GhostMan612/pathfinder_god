# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

"""
FastAPI application factory for Pathfinder God Hub.
"""
import sqlite3
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import (
    ask,
    campaign,
    combat,
    encounter,
    face,
    generate,
    loot,
    maps,
    monitoring,
    rules,
    stage,
    voice,
)
from app.api.monitoring import MetricsMiddleware
from app.api.security import (
    API_KEY_HEADER_NAME,
    AUTHORIZATION_HEADER,
    ClientNetworkMiddleware,
    OriginHostValidationMiddleware,
    RateLimitMiddleware,
    RequestLoggingMiddleware,
    SecurityHeadersMiddleware,
    WebSocketLimitMiddleware,
    require_access,
)
from app.config import settings
from app.db.connect import is_database_busy
from app.db.repository import CampaignRepository
from app.netguard import startup_guard
from app.routers import homebrew


@asynccontextmanager
async def lifespan(app: FastAPI):
    import logging

    CampaignRepository(str(settings.data_dir / "campaign.db"))
    from app.db.homebrew_repo import ensure_homebrew_schema

    ensure_homebrew_schema(settings.data_dir / "campaign.db")
    # WO-02: refuse an unsafe bind instead of warning about it. This also
    # covers a hub started as `uvicorn app.main:app` rather than via run().
    startup_guard(settings)
    # WO-03: print the pin phones pair with, or say why they cannot pair.
    from app.tls_pin import log_transport

    log_transport(settings)
    # WO-08: baseline CPU counters so /health/detailed never has to sleep.
    from app.api.monitoring import prime_cpu_counters

    prime_cpu_counters()
    from app.discovery import start_advertisement, stop_advertisement
    advertised = start_advertisement(
        settings.port,
        settings.version,
        settings.ollama_model,
        tls=settings.tls_enabled,
        host=settings.host,
    )
    logging.getLogger(__name__).debug("mDNS advertisement live: %s", advertised)
    yield
    stop_advertisement()


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=settings.version,
        description="A local Pathfinder GM (RAG + Ollama) served to the companion app.",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    # Security & observability middleware (order matters - first added = outermost)
    # DNS-rebinding gate (MB1-M1, audit #22): outermost, so a foreign origin
    # is rejected before rate limiting, logging, or any tool/LLM work runs.
    # Pure ASGI so the same gate covers the websocket scope.
    app.add_middleware(OriginHostValidationMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(RateLimitMiddleware, requests_per_minute=100)
    app.add_middleware(MetricsMiddleware)
    # Client allow-list (WO-02): added last, so it is the outermost layer and
    # a peer outside PFGOD_ALLOWED_CLIENT_CIDRS is refused before the gate,
    # the rate limiter or any route runs. Loopback always passes.
    # Websocket caps (WO-07): the HTTP limiter above never sees websockets.
    app.add_middleware(WebSocketLimitMiddleware)
    app.add_middleware(ClientNetworkMiddleware)

    # CORS for the Spoke (phone on the LAN).
    #
    # This used to be allow_origins=["*"] with allow_credentials=True, on a service
    # bound to 0.0.0.0 and therefore reachable at http://<laptop-lan-ip>:8000.
    # Starlette's CORSMiddleware does NOT emit a literal "*" in that combination -
    # it does something worse. From starlette/middleware/cors.py:
    #
    #     # If credentials are allowed, then we must respond with the specific origin instead of '*'.
    #     if self.allow_all_origins and self.allow_credentials:
    #         self.allow_explicit_origin(headers, origin)
    #
    # so it reflects the caller's own Origin back verbatim and sets
    # Access-Control-Allow-Credentials: true. That is a *valid* CORS response, so
    # the browser lets the attacker's JavaScript read it: any web page the user
    # visited could issue cross-origin fetches to the laptop's LAN address and read
    # the replies. /ask and /rules/search need no credentials at all, so the answers
    # were readable directly. This is a published Starlette advisory, not a
    # theoretical concern (GHSA-9jfm-9rc6-2hfq). Starlette's own docs agree the
    # config was invalid: "allow_origins, allow_methods and allow_headers cannot be
    # set to ['*'] for credentials to be allowed, all of them must be explicitly
    # specified."
    #
    # The Spoke is a native Android client and does not use CORS at all; only the
    # Command Center and local tooling are browser origins, and they run on
    # localhost. Pinned to real origins, and credentials are off - the API key
    # travels in an explicit header, never as a cookie.
    allowed_origins = [
        "http://localhost:8000",
        "http://127.0.0.1:8000",
        "http://10.0.2.2:8000",  # emulator -> host loopback
    ]
    # The configured bind host is only useful as an origin when it is a real,
    # dialable address. A wildcard bind (0.0.0.0, as Docker uses inside its
    # container) is not one, so it is skipped. A real address (the Wi-Fi
    # address set as PFGOD_HOST) is honoured.
    bind_host = settings.host.strip()
    if bind_host and bind_host not in ("0.0.0.0", "::", "[::]", "*"):
        allowed_origins.append(f"http://{bind_host}:{settings.port}")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", API_KEY_HEADER_NAME, AUTHORIZATION_HEADER],
    )

    # Routers
    # One access rule for every route (WO-01): each router is mounted behind
    # require_access, except the short public list below. require_access is
    # the single place that decides; no router keeps its own key check.
    #   public: GET /health, GET /version (monitoring.public_router)
    #           GET /, GET|POST /play/login, /play/static/* (face.public_router)
    # The face's own pages sit behind face.require_face_access instead, which
    # is the same rule plus the login cookie, so a browser lands on the login
    # page rather than a bare 401.
    #
    # /health is served by monitoring (HealthResponse has six fields and
    # matches shared/openapi.yaml). app.api.health used to register a second,
    # four-field /health ahead of it, which is the one that won.
    guarded = [Depends(require_access)]
    app.include_router(monitoring.public_router)
    app.include_router(face.public_router)
    app.include_router(ask.router, dependencies=guarded)
    app.include_router(ask.stream_router, dependencies=guarded)
    app.include_router(loot.router, dependencies=guarded)
    app.include_router(generate.router, dependencies=guarded)
    app.include_router(rules.router, dependencies=guarded)
    app.include_router(campaign.router, dependencies=guarded)
    app.include_router(monitoring.router, dependencies=guarded)
    app.include_router(combat.router, dependencies=guarded)
    app.include_router(encounter.router, dependencies=guarded)
    app.include_router(maps.router, dependencies=guarded)
    app.include_router(stage.router, dependencies=guarded)
    app.include_router(face.router)
    app.include_router(voice.router, dependencies=guarded)
    app.include_router(homebrew.router, dependencies=guarded)

    # loot.router was registered twice (lines 80 and 88). FastAPI emitted
    #   UserWarning: Duplicate Operation ID generate_loot_generate_loot_post
    # and POST /generate/loot appeared twice in /openapi.json, which breaks
    # strict Kotlin openapi codegen. The first registration is the one that
    # wins for routing, so loot must stay ahead of generate.router.

    # WO-09: a writer that waited out busy_timeout answers 503 with a fixed
    # message, so the app can retry; any other SQLite error stays a 500.
    @app.exception_handler(sqlite3.OperationalError)
    async def _sqlite_operational_error(request: Request, exc: sqlite3.OperationalError):
        if is_database_busy(exc):
            return JSONResponse(
                status_code=503,
                content={"detail": "database busy"},
                headers={"Retry-After": "1"},
            )
        raise exc

    # The key check above lives in router-level dependencies, which FastAPI
    # leaves out of the schema, so /openapi.json (and shared/openapi.yaml)
    # would show every route as open. Generated clients read `security` to
    # decide whether to send X-API-Key, so declare it on every operation that
    # is not on the public routers. Documentation only; require_access is
    # still the one place that decides.
    public_operations = {
        (method.lower(), route.path)
        for router in (monitoring.public_router, face.public_router)
        for route in router.routes
        for method in (getattr(route, "methods", None) or ())
    }
    build_schema = app.openapi

    def openapi_with_key_security() -> dict:
        if app.openapi_schema:
            return app.openapi_schema
        schema = build_schema()
        components = schema.setdefault("components", {})
        components.setdefault("securitySchemes", {}).update(
            {
                "HTTPBearer": {"type": "http", "scheme": "bearer"},
                "APIKeyHeader": {"type": "apiKey", "in": "header", "name": API_KEY_HEADER_NAME},
            }
        )
        for path, operations in schema.get("paths", {}).items():
            for method, operation in operations.items():
                if not isinstance(operation, dict) or (method, path) in public_operations:
                    continue
                operation["security"] = [{"HTTPBearer": []}, {"APIKeyHeader": []}]
        app.openapi_schema = schema
        return schema

    app.openapi = openapi_with_key_security

    return app


app = create_app()

def run() -> None:
    """Start uvicorn from the hub's own settings (``python -m app.main``).

    The start scripts call this instead of ``uvicorn --host ...`` so the bind
    address, TLS files and the startup guard all come from PFGOD_* settings.
    """
    import logging

    import uvicorn

    startup_guard(settings)
    kwargs: dict = {"host": settings.host, "port": settings.port}
    if settings.tls_enabled:
        if not settings.tls_certfile or not settings.tls_certfile.is_file():
            logging.getLogger(__name__).error("TLS enabled but tls_certfile not found: %s", settings.tls_certfile)
            raise FileNotFoundError(f"TLS certfile not found: {settings.tls_certfile}")
        if not settings.tls_keyfile or not settings.tls_keyfile.is_file():
            logging.getLogger(__name__).error("TLS enabled but tls_keyfile not found: %s", settings.tls_keyfile)
            raise FileNotFoundError(f"TLS keyfile not found: {settings.tls_keyfile}")
        kwargs["ssl_certfile"] = str(settings.tls_certfile)
        kwargs["ssl_keyfile"] = str(settings.tls_keyfile)
    uvicorn.run(app, **kwargs)


if __name__ == "__main__":
    run()
