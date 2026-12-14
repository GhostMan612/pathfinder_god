# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

"""
Security middleware and authentication for production FastAPI deployment.
Includes the hub's single access rule (API key, or loopback when keyless),
rate limiting, and security headers. There is no JWT path: the hub issues
no tokens, so a Bearer value is read as an API key.
"""
from __future__ import annotations

import enum
import hashlib
import ipaddress
import logging
import secrets
import time
from collections.abc import Callable
from datetime import UTC, datetime
from urllib.parse import urlparse

from fastapi import HTTPException, Request, Response, WebSocket, WebSocketException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import HTTPConnection
from starlette.responses import JSONResponse
from starlette.types import ASGIApp

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)

API_KEY_HEADER_NAME = "X-API-Key"
AUTHORIZATION_HEADER = "Authorization"

def hash_api_key(api_key: str) -> str:
    """Hash an API key for storage."""
    return hashlib.sha256(api_key.encode()).hexdigest()


def verify_api_key(api_key: str, hashed: str) -> bool:
    """Verify an API key against its hash."""
    return secrets.compare_digest(hash_api_key(api_key), hashed)


class AccessDecision(enum.Enum):
    """Outcome of the one access rule every route goes through."""

    ALLOW = "allow"
    DENY_401 = "deny_401"  # credentials missing or not a valid key
    DENY_403 = "deny_403"  # keyless hub, caller is not this machine


KEYLESS_LAN_DETAIL = "LAN access needs PFGOD_API_KEY_SHA256"
AUTH_REQUIRED_DETAIL = "Invalid authentication credentials"


def is_loopback_host(host: str | None) -> bool:
    """True for 127.0.0.0/8 and ::1 (the emulator arrives as loopback too)."""
    if not host:
        return False
    try:
        return ipaddress.ip_address(host.strip("[]")).is_loopback
    except ValueError:
        return False


def presented_key(headers, query_params=None) -> str:
    """The key a caller presented: X-API-Key, else ``Bearer <key>``.

    A Bearer value is an API key, never a JWT: the hub issues no tokens.
    ``query_params`` is read only for websockets, whose browser API cannot
    set headers; HTTP keys never travel in URLs.
    """
    key = headers.get(API_KEY_HEADER_NAME) or ""
    if not key:
        auth = headers.get(AUTHORIZATION_HEADER) or ""
        if auth.lower().startswith("bearer "):
            key = auth[7:].strip()
    if not key and query_params is not None:
        key = query_params.get("api_key") or ""
    return key


def access_decision(
    client_host: str | None,
    api_key: str,
    settings: Settings,
) -> AccessDecision:
    """The single access rule (WO-01).

    - Key configured: a valid key is required, from any peer.
    - No key configured: only this machine's loopback gets in; every other
      peer is refused with 403 so a fresh install is never open to the LAN.
    """
    expected = (settings.api_key_sha256 or "").strip()
    if expected:
        if api_key and verify_api_key(api_key, expected):
            return AccessDecision.ALLOW
        return AccessDecision.DENY_401
    if is_loopback_host(client_host):
        return AccessDecision.ALLOW
    return AccessDecision.DENY_403


def _principal(api_key: str, decision: AccessDecision) -> dict:
    if api_key and decision is AccessDecision.ALLOW and (get_settings().api_key_sha256 or "").strip():
        return {"type": "api_key", "key": api_key[:8] + "..."}
    return {"type": "local"}


async def require_access(conn: HTTPConnection) -> dict:
    """FastAPI dependency for HTTP and websocket routes alike.

    Raises 401/403 on HTTP; on a websocket it closes the handshake with
    1008 before the endpoint's accept() runs.
    """
    is_ws = conn.scope.get("type") == "websocket"
    key = presented_key(conn.headers, conn.query_params if is_ws else None)
    client_host = conn.client.host if conn.client else None
    decision = access_decision(client_host, key, get_settings())
    if decision is AccessDecision.ALLOW:
        return _principal(key, decision)
    if is_ws:
        raise WebSocketException(code=1008, reason="authentication required")
    if decision is AccessDecision.DENY_403:
        raise HTTPException(status_code=403, detail=KEYLESS_LAN_DETAIL)
    raise HTTPException(
        status_code=401,
        detail=AUTH_REQUIRED_DETAIL,
        headers={"WWW-Authenticate": "Bearer"},
    )


# Existing `Depends(require_auth)` call sites keep working unchanged.
require_auth = require_access


def ws_access_ok(websocket: WebSocket) -> bool:
    """The same rule for code that checks a websocket by hand."""
    key = presented_key(websocket.headers, getattr(websocket, "query_params", None))
    peer = getattr(websocket, "client", None)
    client_host = peer.host if peer else None
    return access_decision(client_host, key, get_settings()) is AccessDecision.ALLOW


# Kept as a name for older imports; it is the shared rule now.
websocket_authorized = ws_access_ok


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


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Rate limiting middleware with configurable limits."""
    
    def __init__(self, app: ASGIApp, requests_per_minute: int = 100):
        super().__init__(app)
        self.limiter = RateLimiter(requests=requests_per_minute, window_seconds=60)
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # /ready is no longer exempt (WO-08): it caches its Ollama probe and
        # needs the key, so a scraper gets the same budget as any client.
        if request.url.path in ("/health", "/metrics"):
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

    The loopback names, the emulator's host loopback, the configured bind
    host when it is a real dialable address (a bare ``0.0.0.0``/``::`` bind
    is not one), and every name listed in PFGOD_ALLOWED_HOSTS (an mDNS
    ``.local`` name or a Tailscale address, for instance).
    """
    if settings is None:
        settings = get_settings()
    hosts = {"localhost", "127.0.0.1", "::1", "10.0.2.2"}
    bind_host = (settings.host or "").strip().strip("[]").lower()
    if bind_host and bind_host not in ("0.0.0.0", "::", "*"):
        hosts.add(bind_host)
    hosts.update(getattr(settings, "allowed_hosts", []) or [])
    return hosts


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


class ClientNetworkMiddleware:
    """Client allow-list by peer address (WO-02).

    Outermost middleware, pure ASGI so it covers HTTP and websockets alike.
    Loopback peers always pass. When PFGOD_ALLOWED_CLIENT_CIDRS is set, any
    other peer must fall inside one of those networks or it gets 403 (HTTP)
    or a 1008 close (websocket) before anything else runs. When the list is
    empty, every peer passes here and the API key decides. The list never
    replaces the key: require_access still runs behind it.

    The peer address is the TCP peer from the ASGI scope. X-Forwarded-For is
    never read: any client can write it.
    """

    def __init__(self, app: ASGIApp):
        self.app = app

    @staticmethod
    def client_allowed(client_host: str | None, cidrs: list[str]) -> bool:
        if not cidrs:
            return True
        if is_loopback_host(client_host):
            return True
        try:
            addr = ipaddress.ip_address((client_host or "").strip("[]"))
        except ValueError:
            return False
        if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is not None:
            addr = addr.ipv4_mapped
        return any(addr in ipaddress.ip_network(cidr, strict=False) for cidr in cidrs)

    async def __call__(self, scope: dict, receive: Callable, send: Callable) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        client = scope.get("client")
        client_host = client[0] if client else None
        if self.client_allowed(client_host, get_settings().allowed_client_cidrs):
            await self.app(scope, receive, send)
            return
        logger.warning("Refused %s from %s: not in PFGOD_ALLOWED_CLIENT_CIDRS", scope.get("path"), client_host)
        if scope["type"] == "websocket":
            await receive()
            await send({"type": "websocket.close", "code": 1008, "reason": "Client not allowed"})
            return
        body = b'{"detail":"Client address not allowed"}'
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


class WebSocketLimiter:
    """Open-socket and connect-rate bookkeeping per socket address (WO-07).

    RateLimitMiddleware is HTTP-only (BaseHTTPMiddleware never sees the
    websocket scope), so 150 sockets from one address all got in while plain
    requests were already being refused. Keys are the TCP peer address from
    the ASGI scope only; no header ever chooses the bucket.
    """

    def __init__(self) -> None:
        self._open: dict[str, int] = {}
        self._connects: dict[str, list[float]] = {}

    def clear(self) -> None:
        self._open.clear()
        self._connects.clear()

    def try_acquire(self, key: str, max_open: int, per_minute: int) -> bool:
        now = time.monotonic()
        recent = [t for t in self._connects.get(key, []) if now - t < 60.0]
        if self._open.get(key, 0) >= max_open or len(recent) >= per_minute:
            if recent:
                self._connects[key] = recent
            else:
                self._connects.pop(key, None)
            return False
        recent.append(now)
        self._connects[key] = recent
        self._open[key] = self._open.get(key, 0) + 1
        return True

    def release(self, key: str) -> None:
        remaining = self._open.get(key, 0) - 1
        if remaining > 0:
            self._open[key] = remaining
        else:
            self._open.pop(key, None)


_ws_limiter = WebSocketLimiter()


class WebSocketLimitMiddleware:
    """Cap websockets per socket address: PFGOD_WS_MAX_PER_IP open at once and
    PFGOD_WS_CONNECTS_PER_MIN new connections a minute. Over either limit the
    socket is closed with 1013 (try again later) before it is accepted.
    Pure ASGI, so the HTTP limiter stays exactly as it was.
    """

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: dict, receive: Callable, send: Callable) -> None:
        if scope["type"] != "websocket":
            await self.app(scope, receive, send)
            return
        client = scope.get("client")
        key = client[0] if client else "unknown"
        settings = get_settings()
        if not _ws_limiter.try_acquire(
            key, settings.ws_max_per_ip, settings.ws_connects_per_min
        ):
            logger.warning("Refused websocket %s from %s: over the per-address limit", scope.get("path"), key)
            await receive()
            await send({"type": "websocket.close", "code": 1013, "reason": "Too many connections"})
            return
        try:
            await self.app(scope, receive, send)
        finally:
            _ws_limiter.release(key)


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
    - Origin present -> its hostname must be in allowed_local_hosts(), else
      403. ``"null"`` and unparseable origins are rejected.

    Private IP literals used to pass as a group (audit M4). That let a page
    served from any private address (a router admin page, another laptop's
    dev server) drive the hub, while legitimate names like a ``.local``
    record or a Tailscale address were turned away. Now only the bind host
    and names listed in PFGOD_ALLOWED_HOSTS pass, besides loopback.
    - Host present -> same check, as the backstop for clients that send no
      Origin. Absent Host is allowed (uvicorn always sets one in practice).

    Pure ASGI (not BaseHTTPMiddleware) so the same gate covers the
    websocket scope: a rejected handshake gets a 1008 close before the
    endpoint's accept() ever runs.
    """

    def __init__(self, app: ASGIApp, allowed_hosts: set[str] | None = None):
        self.app = app
        # None means "read the settings on each request", so a changed
        # PFGOD_ALLOWED_HOSTS or bind host is honoured without a rebuild.
        self._fixed_hosts = allowed_hosts

    @property
    def allowed_hosts(self) -> set[str]:
        if self._fixed_hosts is not None:
            return self._fixed_hosts
        return allowed_local_hosts()

    def _hostname_allowed(self, host: str | None) -> bool:
        if host is None:
            return False
        return host in self.allowed_hosts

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


def _trusted_proxy_networks(raw: str) -> list[ipaddress.IPv4Network | ipaddress.IPv6Network]:
    networks = []
    for part in (raw or "").split(","):
        part = part.strip()
        if not part:
            continue
        try:
            networks.append(ipaddress.ip_network(part, strict=False))
        except ValueError:
            logger.warning("Ignoring invalid PFGOD_TRUSTED_PROXIES entry")
    return networks


def _in_networks(address: str, networks) -> bool:
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return False
    return any(ip in network for network in networks)


def get_client_ip(request: Request) -> str:
    """The client address for audit logs (WO-11).

    The socket peer, always, unless that peer is a configured trusted proxy
    (PFGOD_TRUSTED_PROXIES). Only then is X-Forwarded-For read, from the
    right, skipping trusted hops, so a client cannot choose the address that
    gets logged by sending the header itself. Audit logging only: rate
    limits and access rules use the socket peer and never this header.
    """
    peer = request.client.host if request.client else None
    if not peer:
        return "unknown"
    networks = _trusted_proxy_networks(get_settings().trusted_proxies)
    if not networks or not _in_networks(peer, networks):
        return peer
    forwarded = request.headers.get("X-Forwarded-For") or ""
    for hop in reversed([h.strip() for h in forwarded.split(",") if h.strip()]):
        try:
            ipaddress.ip_address(hop)
        except ValueError:
            return peer
        if not _in_networks(hop, networks):
            return hop
    return peer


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
    "hash_api_key",
    "verify_api_key",
    "AccessDecision",
    "access_decision",
    "is_loopback_host",
    "ClientNetworkMiddleware",
    "presented_key",
    "require_access",
    "require_auth",
    "ws_access_ok",
    "websocket_authorized",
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