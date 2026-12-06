# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

"""
Security middleware and authentication for production FastAPI deployment.
Includes JWT authentication, API key validation, rate limiting, and security headers.
"""
from __future__ import annotations

import hashlib
import ipaddress
import logging
import secrets
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from urllib.parse import urlparse

import jwt
from fastapi import Depends, HTTPException, Request, Response, WebSocket
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from starlette.types import ASGIApp

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30
REFRESH_TOKEN_EXPIRE_DAYS = 7
API_KEY_HEADER_NAME = "X-API-Key"
AUTHORIZATION_HEADER = "Authorization"

def generate_api_key() -> str:
    """Generate a secure API key."""
    return f"pfg_{secrets.token_urlsafe(32)}"


def hash_api_key(api_key: str) -> str:
    """Hash an API key for storage."""
    return hashlib.sha256(api_key.encode()).hexdigest()


def verify_api_key(api_key: str, hashed: str) -> bool:
    """Verify an API key against its hash."""
    return secrets.compare_digest(hash_api_key(api_key), hashed)


def websocket_authorized(websocket: WebSocket) -> bool:
    """Websocket auth, enforced only when a key is configured.

    HTTP Depends helpers cannot be reused on a WebSocket scope, and keyless
    local installs are a supported mode. When the operator has configured a
    key, state-changing websocket frames must present it as X-API-Key, a
    bearer token, or the ``api_key`` query parameter.
    """
    expected = (get_settings().api_key_sha256 or "").strip()
    if not expected:
        return True
    key = (
        websocket.headers.get(API_KEY_HEADER_NAME)
        or websocket.query_params.get("api_key")
        or ""
    )
    auth = websocket.headers.get(AUTHORIZATION_HEADER) or ""
    if not key and auth.lower().startswith("bearer "):
        key = auth[7:].strip()
    return bool(key) and verify_api_key(key, expected)


def _require_secret_key(settings: Settings) -> str:
    key = settings.secret_key or ""
    if len(key) < 32:
        raise RuntimeError("PFGOD_SECRET_KEY must be at least 32 characters")
    return key


def create_access_token(
    subject: str,
    expires_delta: timedelta | None = None,
    settings: Settings | None = None
) -> str:
    if settings is None:
        settings = get_settings()

    expire = datetime.now(UTC) + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode = {"sub": subject, "exp": expire, "type": "access"}
    return jwt.encode(to_encode, _require_secret_key(settings), algorithm=ALGORITHM)


def create_refresh_token(subject: str, settings: Settings | None = None) -> str:
    if settings is None:
        settings = get_settings()

    expire = datetime.now(UTC) + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    to_encode = {"sub": subject, "exp": expire, "type": "refresh"}
    return jwt.encode(to_encode, _require_secret_key(settings), algorithm=ALGORITHM)


def decode_token(token: str, settings: Settings | None = None) -> dict:
    if settings is None:
        settings = get_settings()

    _require_secret_key(settings)
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
        if payload.get("type") != "access":
            raise HTTPException(status_code=401, detail="Invalid token type")
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except HTTPException:
        raise
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")


class RateLimiter:
    """In-memory rate limiter with sliding window."""
    
    def __init__(self, requests: int, window_seconds: int):
        self.requests = requests
        self.window_seconds = window_seconds
        self._requests: dict[str, list[float]] = {}
    
    def is_allowed(self, key: str) -> bool:
        now = time.time()
        window_start = now - self.window_seconds

        # Prune every stale bucket, not just this key's. Pruning only the key
        # being checked meant each distinct client key's timestamp list lived
        # forever - unbounded memory growth, previously triggerable by one client
        # spoofing X-Forwarded-For with random values.
        self._prune(window_start)

        if len(self._requests) > 10_000:
            # Refuse new clients rather than grow without bound.
            return False

        if key in self._requests:
            self._requests[key] = [ts for ts in self._requests[key] if ts > window_start]
        else:
            self._requests[key] = []

        if len(self._requests[key]) >= self.requests:
            return False

        self._requests[key].append(now)
        return True

    def _prune(self, window_start: float) -> None:
        stale = [
            k for k, ts in self._requests.items()
            if not ts or ts[-1] <= window_start
        ]
        for k in stale:
            del self._requests[k]
    
    def get_remaining(self, key: str) -> int:
        now = time.time()
        window_start = now - self.window_seconds
        if key in self._requests:
            self._requests[key] = [ts for ts in self._requests[key] if ts > window_start]
            return max(0, self.requests - len(self._requests[key]))
        return self.requests
    
    def get_reset_time(self, key: str) -> int:
        if self._requests.get(key):
            return int(self._requests[key][0] + self.window_seconds)
        return int(time.time() + self.window_seconds)


_api_rate_limiter = RateLimiter(requests=100, window_seconds=60)
_auth_rate_limiter = RateLimiter(requests=10, window_seconds=300)


security = HTTPBearer(auto_error=False)
api_key_header = APIKeyHeader(name=API_KEY_HEADER_NAME, auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    api_key: str | None = Depends(api_key_header),
    settings: Settings = Depends(get_settings)
) -> dict:
    """Extract and validate user identity from JWT or API key."""
    
    if api_key:
        # This used to be `if api_key.startswith("pfg_"): return ...`, so any
        # string beginning with pfg_ authenticated as a valid principal.
        # hash_api_key and verify_api_key were dead code - never called anywhere -
        # and /campaign/export proved it by returning a full campaign dump to
        # X-API-Key: pfg_x. The hub binds 0.0.0.0:8000, so anything on the LAN
        # could read and destroy the campaign.
        expected = (settings.api_key_sha256 or "").strip()
        if not expected:
            raise HTTPException(
                status_code=401,
                detail="API-key authentication is not configured",
            )
        if verify_api_key(api_key, expected):
            return {"type": "api_key", "key": api_key[:8] + "..."}
        raise HTTPException(status_code=403, detail="Invalid API key")
    
    if credentials:
        try:
            payload = decode_token(credentials.credentials)
            return {
                "type": "jwt",
                "sub": payload.get("sub"),
                "exp": payload.get("exp"),
                "token_type": payload.get("type", "access")
            }
        except HTTPException:
            pass
    
    raise HTTPException(
        status_code=401,
        detail="Invalid authentication credentials",
        headers={"WWW-Authenticate": "Bearer"}
    )


async def require_auth(user: dict = Depends(get_current_user)) -> dict:
    """Dependency that requires authentication."""
    return user


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Rate limiting middleware with configurable limits."""
    
    def __init__(self, app: ASGIApp, requests_per_minute: int = 100):
        super().__init__(app)
        self.limiter = RateLimiter(requests=requests_per_minute, window_seconds=60)
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        if request.url.path in ("/health", "/ready", "/metrics"):
            return await call_next(request)
        
        client_ip = request.client.host if request.client else "unknown"
        # Do NOT read X-Forwarded-For here. There is no trusted proxy in front of
        # the hub, so any client chose its own rate-limit bucket by sending a
        # random header - the 100 req/min limit was fully bypassable, and every
        # spoofed value permanently added a bucket to the limiter's table.

        if not self.limiter.is_allowed(client_ip):
            reset_time = self.limiter.get_reset_time(client_ip)
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded"},
                headers={
                    "X-RateLimit-Limit": "100",
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": str(reset_time),
                    "Retry-After": str(self.limiter.window_seconds),
                }
            )
        
        response = await call_next(request)
        
        response.headers["X-RateLimit-Limit"] = "100"
        response.headers["X-RateLimit-Remaining"] = str(self.limiter.get_remaining(client_ip))
        response.headers["X-RateLimit-Reset"] = str(self.limiter.get_reset_time(client_ip))
        
        return response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add security headers to all responses."""
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        response = await call_next(request)
        
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' https://cdn.jsdelivr.net; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; "
            "font-src 'self'; "
            "connect-src 'self' ws: wss:; "
            "frame-ancestors 'none'; "
            "base-uri 'self'; "
            "form-action 'self'"
        )
        
        return response


def allowed_local_hosts(settings: Settings | None = None) -> set[str]:
    """Hostnames a browser or native client may address this hub by.

    Fixed set: the loopback names, the emulator's host loopback, and the
    configured bind host when it is a real dialable address (a bare
    ``0.0.0.0``/``::`` bind is not one — no browser can navigate to it).
    """
    if settings is None:
        settings = get_settings()
    hosts = {"localhost", "127.0.0.1", "::1", "10.0.2.2"}
    bind_host = (settings.host or "").strip().strip("[]").lower()
    if bind_host and bind_host not in ("0.0.0.0", "::", "*"):
        hosts.add(bind_host)
    return hosts


def _is_local_ip_literal(host: str) -> bool:
    """True when `host` is a loopback or private-network IP literal.

    The /play face may be opened via the laptop's LAN IP, which is never
    the configured bind host (the default bind is 0.0.0.0), so a bare
    exact-set check would 403 the hub's own dashboard. A private IP
    literal cannot be a rebinding origin: the attack's Origin/Host are
    always the attacker's DNS name, never an IP literal, and a page served
    from a public IP is rejected because public literals are not local.
    """
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return False
    return bool(addr.is_loopback or addr.is_private or addr.is_link_local)


def _hostname_from_origin(origin: str) -> str | None:
    """Hostname of an Origin header value, or None if it has none / won't parse.

    Parsing uses urlparse, never ``split(":")[0]``: the book's snippet
    breaks ``"[::1]:8000"`` into ``"["`` (audit #22 correction C5).
    """
    try:
        host = urlparse(origin).hostname
    except ValueError:
        return None
    if not host:
        return None
    return host.rstrip(".").lower() or None


def _hostname_from_host_header(value: str) -> str | None:
    """Hostname of a Host header value (``example.com:8000``, ``[::1]:8000``)."""
    try:
        host = urlparse(f"//{value}").hostname
    except ValueError:
        return None
    if not host:
        return None
    return host.rstrip(".").lower() or None


class OriginHostValidationMiddleware:
    """DNS-rebinding gate (MB1-M1, audit #22): reject browser requests from
    foreign origins before any tool or LLM work runs.

    Browsers always send Origin on POST and on WebSocket handshakes, so a
    page the user visited cannot drive the hub's unauthenticated surface by
    rebinding its own hostname to 127.0.0.1 / the LAN IP. CORS does NOT do
    this: it governs response readability, not request execution — a simple
    POST executes and its effects (compute burn, state writes) stand even
    when the page cannot read the reply (see MB1-m1).

    Rules, per request:
    - No Origin header -> allowed. The native spoke sends none, Command
      Center is requests-based, curl sends none.
    - Origin present -> its hostname must be in the allowlist or be a
      local IP literal, else 403. ``"null"`` and unparseable origins are
      rejected.
    - Host present -> same check, as the backstop for clients that send no
      Origin. Absent Host is allowed (uvicorn always sets one in practice).

    Pure ASGI (not BaseHTTPMiddleware) so the same gate covers the
    websocket scope: a rejected handshake gets a 1008 close before the
    endpoint's accept() ever runs.
    """

    def __init__(self, app: ASGIApp, allowed_hosts: set[str] | None = None):
        self.app = app
        self.allowed_hosts = allowed_hosts if allowed_hosts is not None else allowed_local_hosts()

    def _hostname_allowed(self, host: str | None) -> bool:
        if host is None:
            return False
        return host in self.allowed_hosts or _is_local_ip_literal(host)

    def _origin_allowed(self, origin: str | None) -> bool:
        if origin is None or not origin.strip():
            return True
        return self._hostname_allowed(_hostname_from_origin(origin))

    def _host_allowed(self, host_header: str | None) -> bool:
        if host_header is None or not host_header.strip():
            return True
        return self._hostname_allowed(_hostname_from_host_header(host_header))

    @staticmethod
    def _headers(scope: dict) -> dict[str, str]:
        return {
            key.decode("latin-1").lower(): value.decode("latin-1")
            for key, value in scope.get("headers", [])
        }

    async def _reject_http(self, send: Callable) -> None:
        body = b'{"detail":"Origin or Host not allowed"}'
        await send(
            {
                "type": "http.response.start",
                "status": 403,
                "headers": [
                    [b"content-type", b"application/json"],
                    [b"content-length", str(len(body)).encode("latin-1")],
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})

    async def __call__(self, scope: dict, receive: Callable, send: Callable) -> None:
        if scope["type"] == "http":
            headers = self._headers(scope)
            if not self._origin_allowed(headers.get("origin")) or not self._host_allowed(headers.get("host")):
                logger.warning(
                    "Rejected %s %s: Origin=%r Host=%r",
                    scope.get("method"),
                    scope.get("path"),
                    headers.get("origin"),
                    headers.get("host"),
                )
                await self._reject_http(send)
                return
            await self.app(scope, receive, send)
            return
        if scope["type"] == "websocket":
            # Read the first message here so a rejected handshake never
            # reaches the endpoint: the app must not accept() first.
            first = await receive()
            if first.get("type") == "websocket.connect":
                headers = self._headers(scope)
                if not self._origin_allowed(headers.get("origin")) or not self._host_allowed(headers.get("host")):
                    logger.warning(
                        "Rejected websocket %s: Origin=%r Host=%r",
                        scope.get("path"),
                        headers.get("origin"),
                        headers.get("host"),
                    )
                    await send(
                        {
                            "type": "websocket.close",
                            "code": 1008,
                            "reason": "Origin or Host not allowed",
                        }
                    )
                    return
            # Replay the first message: the app must see the connect first.
            first_sent = False

            async def replay_receive() -> dict:
                nonlocal first_sent
                if not first_sent:
                    first_sent = True
                    return first
                return await receive()

            await self.app(scope, replay_receive, send)
            return
        await self.app(scope, receive, send)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Structured request/response logging."""
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        start_time = time.time()
        
        request_id = secrets.token_hex(8)
        request.state.request_id = request_id
        
        logger.info(
            "Request started",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "query": str(request.query_params),
                "client_ip": request.client.host if request.client else "unknown",
            }
        )
        
        try:
            response = await call_next(request)
            
            duration_ms = (time.time() - start_time) * 1000
            
            logger.info(
                "Request completed",
                extra={
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": response.status_code,
                    "duration_ms": round(duration_ms, 2),
                }
            )
            
            response.headers["X-Request-ID"] = request_id
            response.headers["X-Response-Time"] = f"{duration_ms:.2f}ms"
            
            return response
            
        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            logger.exception(
                "Request failed",
                extra={
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "duration_ms": round(duration_ms, 2),
                    "error": str(e),
                }
            )
            raise


class AuditLogger:
    """Audit logging for security-relevant events."""
    
    def __init__(self):
        self.logger = logging.getLogger("audit")
    
    def log_auth_attempt(self, success: bool, identifier: str, ip: str, method: str = "password"):
        """Log authentication attempt."""
        self.logger.info(
            "Authentication attempt",
            extra={
                "event_type": "auth_attempt",
                "success": success,
                "identifier": identifier,
                "ip": ip,
                "method": method,
                "timestamp": datetime.now(UTC).isoformat(),
            }
        )
    
    def log_api_access(self, api_key_prefix: str, endpoint: str, ip: str, success: bool):
        """Log API key access."""
        self.logger.info(
            "API access",
            extra={
                "event_type": "api_access",
                "api_key_prefix": api_key_prefix,
                "endpoint": endpoint,
                "ip": ip,
                "success": success,
                "timestamp": datetime.now(UTC).isoformat(),
            }
        )
    
    def log_data_access(self, user_id: str, resource: str, action: str, ip: str):
        """Log data access for audit trail."""
        self.logger.info(
            "Data access",
            extra={
                "event_type": "data_access",
                "user_id": user_id,
                "resource": resource,
                "action": action,
                "ip": ip,
                "timestamp": datetime.now(UTC).isoformat(),
            }
        )
    
    def log_admin_action(self, admin_id: str, action: str, target: str, ip: str):
        """Log administrative actions."""
        self.logger.warning(
            "Admin action",
            extra={
                "event_type": "admin_action",
                "admin_id": admin_id,
                "action": action,
                "target": target,
                "ip": ip,
                "timestamp": datetime.now(UTC).isoformat(),
            }
        )
    
    def log_security_event(self, event_type: str, details: dict, ip: str, severity: str = "warning"):
        """Log security-relevant events."""
        self.logger.log(
            logging.WARNING if severity == "warning" else logging.ERROR,
            f"Security event: {event_type}",
            extra={
                "event_type": f"security_{event_type}",
                "details": details,
                "ip": ip,
                "severity": severity,
                "timestamp": datetime.now(UTC).isoformat(),
            }
        )


audit_logger = AuditLogger()


def sanitize_input(value: str, max_length: int = 10000) -> str:
    """Sanitize user input to prevent injection attacks."""
    if not isinstance(value, str):
        return str(value)
    
    value = value[:max_length]
    
    value = value.replace("\x00", "")
    
    import html
    return html.escape(value)


def validate_pagination(page: int = 1, size: int = 20, max_size: int = 100) -> tuple[int, int]:
    """Validate pagination parameters."""
    page = max(1, page)
    size = min(max(1, size), max_size)
    return page, size


def get_rate_limiter() -> RateLimiter:
    return _api_rate_limiter


def get_audit_logger() -> AuditLogger:
    return audit_logger


def get_client_ip(request: Request) -> str:
    """Extract client IP from request."""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client:
        return request.client.host
    return "unknown"


def create_error_response(
    status_code: int,
    message: str,
    detail: str | None = None,
    request_id: str | None = None
) -> JSONResponse:
    """Create standardized error response."""
    content = {
        "error": message,
        "status_code": status_code,
    }
    if detail:
        content["detail"] = detail
    if request_id:
        content["request_id"] = request_id
    
    return JSONResponse(status_code=status_code, content=content)


__all__ = [
    "generate_api_key",
    "hash_api_key",
    "verify_api_key",
    "websocket_authorized",
    "create_access_token",
    "create_refresh_token",
    "decode_token",
    "get_current_user",
    "require_auth",
    "RateLimiter",
    "RateLimitMiddleware",
    "_api_rate_limiter",
    "_auth_rate_limiter",
    "get_rate_limiter",
    "OriginHostValidationMiddleware",
    "allowed_local_hosts",
    "SecurityHeadersMiddleware",
    "RequestLoggingMiddleware",
    "AuditLogger",
    "audit_logger",
    "get_audit_logger",
    "sanitize_input",
    "validate_pagination",
    "get_client_ip",
    "create_error_response",
]