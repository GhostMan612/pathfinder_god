# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

"""
Health check and monitoring endpoints for production deployment.
Provides liveness, readiness, and detailed health checks.
"""
from __future__ import annotations

import logging
import platform
import sys
import time
from datetime import UTC, datetime

import anyio
import psutil
from fastapi import APIRouter, Depends
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

from app.api.deps import get_repo
from app.config import Settings, get_settings
from app.db.repository import CampaignRepository

logger = logging.getLogger(__name__)

router = APIRouter(tags=["monitoring"])
# Liveness and version only. main.py mounts `router` behind require_access
# and this one without it, so a Docker healthcheck still works with a key set.
public_router = APIRouter(tags=["monitoring"])


# ─── Response Models ───

class HealthResponse(BaseModel):
    status: str
    version: str
    ollama_model: str
    databases_found: list[str]
    timestamp: str
    uptime_seconds: float


class ReadinessResponse(BaseModel):
    status: str
    checks: dict[str, str]
    timestamp: str


class MetricsResponse(BaseModel):
    requests_total: int
    requests_per_second: float
    average_response_time_ms: float
    error_rate: float
    uptime_seconds: float
    memory_usage_mb: float
    cpu_percent: float
    disk_usage_percent: float
    active_connections: int


class DetailedHealthResponse(BaseModel):
    status: str
    version: str
    environment: str
    ollama_model: str
    databases_found: list[str]
    timestamp: str
    uptime_seconds: float
    system: dict
    database: dict
    ollama: dict
    checks: dict[str, str]


class VersionResponse(BaseModel):
    version: str
    environment: str
    ollama_model: str
    python_version: str
    platform: str
    build_date: str | None = None



# ─── Global Metrics ───

_start_time = time.time()
_request_count = 0
_error_count = 0
_total_response_time = 0.0


def record_request(duration_ms: float, is_error: bool = False):
    """Record request metrics."""
    global _request_count, _error_count, _total_response_time
    _request_count += 1
    if is_error:
        _error_count += 1
    _total_response_time += duration_ms


def get_metrics() -> dict:
    """Get current metrics snapshot."""
    uptime = time.time() - _start_time
    rps = _request_count / uptime if uptime > 0 else 0
    avg_response = _total_response_time / _request_count if _request_count > 0 else 0
    error_rate = _error_count / _request_count if _request_count > 0 else 0
    
    mem = _PROCESS.memory_info()
    cpu = _PROCESS.cpu_percent(interval=None)
    disk = psutil.disk_usage('/')
    
    return {
        "requests_total": _request_count,
        "requests_per_second": round(rps, 2),
        "average_response_time_ms": round(avg_response, 2),
        "error_rate": round(error_rate, 4),
        "uptime_seconds": round(uptime, 1),
        "memory_usage_mb": round(mem.rss / 1024 / 1024, 1),
        "cpu_percent": round(cpu, 1),
        "disk_usage_percent": round(disk.percent, 1),
        "active_connections": 0,  # Would need connection pool tracking
    }


# ─── Health Check Functions ───

async def check_database(repo: CampaignRepository) -> tuple[bool, str]:
    """Check database connectivity."""

    def _probe() -> None:
        with repo._conn() as conn:
            conn.execute("SELECT 1").fetchone()

    try:
        # Synchronous sqlite from an async probe function, called on a timer.
        await anyio.to_thread.run_sync(_probe)
        return True, "ok"
    except Exception as e:
        # The detail (often a filesystem path) goes to the log, not the client.
        logger.warning("database check failed: %s", e)
        return False, f"error ({type(e).__name__})"


async def check_ollama(settings) -> tuple[bool, str]:
    """Check Ollama connectivity through the shared gateway."""
    try:
        from app.llm.gateway import get_gateway

        await get_gateway().tags()
        return True, "ok"
    except Exception as e:
        # httpx errors can carry the Ollama URL; keep it in the log only.
        logger.warning("ollama check failed: %s", e)
        return False, "unreachable"


# /ready is a probe target: callers hit it every few seconds. One Ollama
# round trip is reused for ready_cache_s (WO-08, audit M11).
_ollama_probe_cache: dict[str, tuple[float, tuple[bool, str]]] = {}


def reset_probe_cache() -> None:
    _ollama_probe_cache.clear()


async def check_ollama_cached(settings) -> tuple[bool, str]:
    now = time.monotonic()
    hit = _ollama_probe_cache.get("ollama")
    if hit is not None and now - hit[0] < settings.ready_cache_s:
        return hit[1]
    result = await check_ollama(settings)
    _ollama_probe_cache["ollama"] = (time.monotonic(), result)
    return result


async def check_rules_db(settings) -> tuple[bool, str]:
    """Require a readable rules source with a supported schema before reporting ready."""
    from app.rag.search import Retriever

    def _probe() -> str | None:
        for path in settings.db_paths:
            if not path.is_file():
                continue
            conn = Retriever._connect(path)
            if conn is None:
                continue
            try:
                tables = Retriever._tables(conn)
                has_rules = "rules" in tables and Retriever._has_column(
                    conn, "rules", "raw_content"
                )
                has_chunks = "chunks" in tables and all(
                    Retriever._has_column(conn, "chunks", column)
                    for column in ("source", "content")
                )
                has_items = "items" in tables and all(
                    Retriever._has_column(conn, "items", column)
                    for column in ("name", "content")
                )
                if has_rules or has_chunks or has_items:
                    return path.name
            except Exception:
                continue
            finally:
                conn.close()
        return None

    try:
        source = await anyio.to_thread.run_sync(_probe)
        if source is None:
            return False, "no readable rules database with a supported schema"
        return True, f"ok ({source})"
    except Exception as e:
        logger.warning("rules database check failed: %s", e)
        return False, f"error ({type(e).__name__})"


async def check_semantic_sidecar(settings) -> tuple[bool, str]:
    """Surface the semantic sidecar's vec state without failing readiness.

    A degraded sidecar is fail-visible, not fatal: vector search is
    unavailable and the RAG path falls back to lexical FTS5 by design, so the
    service can still handle requests. This check reports the state in the
    ``semantic_vec`` entry and never flips readiness to not_ready.
    """
    from app.rag.semantic_spine.store import SemanticStore

    if not settings.semantic_enabled:
        return True, "disabled"
    index_path = settings.semantic_index_path
    if not index_path.is_file():
        return True, "absent; lexical fallback"
    source = next((p for p in settings.db_paths if p.exists()), None)
    if source is None:
        return True, "no rules source; lexical fallback"

    def _probe() -> dict:
        return SemanticStore(index_path, source).status(deep=False)

    try:
        status = await anyio.to_thread.run_sync(_probe)
    except Exception as e:
        return True, f"unavailable ({type(e).__name__}); lexical fallback"
    state = status.get("state", "unknown")
    if state == "ready":
        return True, "ok"
    if state == "degraded":
        reason = status.get("vec_reason", "sqlite-vec unavailable")
        return True, f"degraded ({reason}); lexical fallback"
    return True, f"{state}; lexical fallback"


async def check_disk_space() -> tuple[bool, str]:
    """Check available disk space."""
    disk = psutil.disk_usage('/')
    free_gb = disk.free / (1024**3)
    if free_gb < 1.0:
        return False, f"Low disk space: {free_gb:.1f}GB free"
    return True, f"{free_gb:.1f}GB free"


_PROCESS = psutil.Process()


def prime_cpu_counters() -> None:
    """Take the baseline CPU readings once at startup.

    psutil's non-blocking cpu_percent() returns 0.0 on its first call, and
    get_metrics() built a fresh Process each time, so it always read 0 (L7).
    """
    psutil.cpu_percent(interval=None)
    _PROCESS.cpu_percent(interval=None)


# ─── Endpoints ───

@public_router.get("/health", response_model=HealthResponse, tags=["monitoring"])
async def health(settings: Settings = Depends(get_settings)):
    """
    Basic liveness probe - indicates the service is running.
    Does NOT check dependencies.
    """
    uptime = time.time() - _start_time

    return HealthResponse(
        status="ok",
        version=settings.version,
        ollama_model=settings.ollama_model,
        databases_found=[p.name for p in settings.db_paths if p.exists()],
        timestamp=datetime.now(UTC).isoformat(),
        uptime_seconds=round(uptime, 1),
    )


@router.get("/ready", response_model=ReadinessResponse, tags=["monitoring"])
async def readiness(
    settings: Settings = Depends(get_settings),
    repo: CampaignRepository = Depends(get_repo),
):
    """
    Readiness probe - checks if service can handle requests.
    Verifies all critical dependencies.
    """
    checks = {}
    all_healthy = True
    
    # Database
    db_ok, db_msg = await check_database(repo)
    checks["database"] = db_msg
    if not db_ok:
        all_healthy = False
    
    # Ollama
    ollama_ok, ollama_msg = await check_ollama_cached(settings)
    checks["ollama"] = ollama_msg
    if not ollama_ok:
        all_healthy = False
    
    # Rules DB
    rules_ok, rules_msg = await check_rules_db(settings)
    checks["rules_db"] = rules_msg
    if not rules_ok:
        all_healthy = False

    # Semantic sidecar (surfaced, never fails readiness - lexical fallback)
    semantic_ok, semantic_msg = await check_semantic_sidecar(settings)
    checks["semantic_vec"] = semantic_msg
    if not semantic_ok:
        all_healthy = False
    
    # Disk space
    disk_ok, disk_msg = await check_disk_space()
    checks["disk_space"] = disk_msg
    if not disk_ok:
        all_healthy = False
    
    status = "ready" if all_healthy else "not_ready"
    
    return ReadinessResponse(
        status=status,
        checks=checks,
        timestamp=datetime.now(UTC).isoformat(),
    )


@router.get("/health/detailed", response_model=DetailedHealthResponse, tags=["monitoring"])
async def detailed_health(
    settings: Settings = Depends(get_settings),
    repo: CampaignRepository = Depends(get_repo),
):
    """
    Detailed health check with system info and dependency status.
    """
    checks = {}
    all_healthy = True
    
    # Database
    db_ok, db_msg = await check_database(repo)
    checks["database"] = db_msg
    if not db_ok:
        all_healthy = False
    
    # Ollama
    ollama_ok, ollama_msg = await check_ollama(settings)
    checks["ollama"] = ollama_msg
    if not ollama_ok:
        all_healthy = False
    
    # Rules DB
    rules_ok, rules_msg = await check_rules_db(settings)
    checks["rules_db"] = rules_msg
    if not rules_ok:
        all_healthy = False

    # Semantic sidecar (surfaced, never fails readiness - lexical fallback)
    semantic_ok, semantic_msg = await check_semantic_sidecar(settings)
    checks["semantic_vec"] = semantic_msg
    if not semantic_ok:
        all_healthy = False
    
    # Disk space
    disk_ok, disk_msg = await check_disk_space()
    checks["disk_space"] = disk_msg
    if not disk_ok:
        all_healthy = False
    
    # System info
    mem = _PROCESS.memory_info()
    disk = psutil.disk_usage('/')
    # interval=None reads the counter primed at startup; interval=0.1 slept
    # inside the request and blocked the event loop (WO-08).
    cpu = psutil.cpu_percent(interval=None)
    
    system_info = {
        "platform": platform.platform(),
        "python_version": sys.version.split()[0],
        "cpu_percent": cpu,
        "memory_percent": psutil.virtual_memory().percent,
        "disk_percent": disk.percent,
        "process_memory_mb": round(mem.rss / 1024 / 1024, 1),
    }
    
    # File name only: the absolute path told every caller where the hub's
    # data lives on disk (WO-08, audit M11).
    database_info = {
        "name": settings.db_paths[0].name if settings.db_paths else "none",
        "exists": settings.db_paths[0].exists() if settings.db_paths else False,
        "size_mb": round(settings.db_paths[0].stat().st_size / 1024 / 1024, 1) if settings.db_paths and settings.db_paths[0].exists() else 0,
    }
    
    ollama_info = {
        "model": settings.ollama_model,
        "reachable": ollama_ok,
    }
    
    return DetailedHealthResponse(
        status="ok" if all_healthy else "degraded",
        version=settings.version,
        environment=settings.environment,
        ollama_model=settings.ollama_model,
        databases_found=[p.name for p in settings.db_paths if p.exists()],
        timestamp=datetime.now(UTC).isoformat(),
        uptime_seconds=round(time.time() - _start_time, 1),
        system=system_info,
        database=database_info,
        ollama=ollama_info,
        checks=checks,
    )


@router.get("/metrics", response_class=PlainTextResponse, tags=["monitoring"])
async def metrics():
    """
    Prometheus-compatible metrics endpoint.
    """
    lines = [
        "# HELP http_requests_total Total HTTP requests",
        "# TYPE http_requests_total counter",
        f"http_requests_total {_request_count}",
        "# HELP http_requests_per_second Requests per second",
        "# TYPE http_requests_per_second gauge",
        f"http_requests_per_second {_request_count / (time.time() - _start_time) if time.time() > _start_time else 0:.2f}",
        "# HELP http_request_duration_ms Average response time in milliseconds",
        "# TYPE http_request_duration_ms gauge",
        f"http_request_duration_ms {_total_response_time / _request_count if _request_count > 0 else 0:.2f}",
        "# HELP http_error_rate Error rate",
        "# TYPE http_error_rate gauge",
        f"http_error_rate {_error_count / _request_count if _request_count > 0 else 0:.4f}",
        "# HELP process_uptime_seconds Process uptime in seconds",
        "# TYPE process_uptime_seconds gauge",
        f"process_uptime_seconds {time.time() - _start_time:.1f}",
        "# HELP process_memory_mb Process memory usage in MB",
        "# TYPE process_memory_mb gauge",
        f"process_memory_mb {psutil.Process().memory_info().rss / 1024 / 1024:.1f}",
        "# HELP process_cpu_percent Process CPU usage",
        "# TYPE process_cpu_percent gauge",
        f"process_cpu_percent {psutil.cpu_percent(interval=None)}",
        "# HELP system_memory_percent System memory usage",
        "# TYPE system_memory_percent gauge",
        f"system_memory_percent {psutil.virtual_memory().percent}",
        "# HELP system_disk_percent System disk usage",
        "# TYPE system_disk_percent gauge",
        f"system_disk_percent {psutil.disk_usage('/').percent}",
    ]
    
    return PlainTextResponse("\n".join(lines) + "\n")


@router.get("/metrics/json", response_model=MetricsResponse, tags=["monitoring"])
async def metrics_json():
    """JSON format metrics for programmatic consumption."""
    return MetricsResponse(**get_metrics())


@public_router.get("/version", tags=["monitoring"], response_model=VersionResponse)
async def version(settings: Settings = Depends(get_settings)) -> VersionResponse:
    """Version information."""
    return VersionResponse(
        version=settings.version,
        environment=settings.environment,
        ollama_model=settings.ollama_model,
        python_version=sys.version.split()[0],
        platform=platform.platform(),
        build_date=settings.build_date or None,
    )


# ─── Request Tracking Middleware Integration ───

class MetricsMiddleware:
    """Middleware to track request metrics."""
    
    def __init__(self, app):
        self.app = app
    
    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        
        start = time.time()
        error = False
        
        async def send_wrapper(message):
            nonlocal error
            if message["type"] == "http.response.start":
                error = message.get("status", 200) >= 400
            await send(message)
        
        try:
            await self.app(scope, receive, send_wrapper)
        except Exception:
            error = True
            raise
        finally:
            duration = (time.time() - start) * 1000
            record_request(duration, error)