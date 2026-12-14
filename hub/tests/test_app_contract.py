# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

"""WO-04: the app's Retrofit routes must exist on the hub and in the contract.

H3: seven homebrew and rule-override calls in HubApi.kt dropped the /api
prefix the hub mounts them under, so every one returned 404. The hub tests
used the right path, so nothing ever compared the two sides. This test reads
the app's own route list and checks each one against the live app and
shared/openapi.yaml. L1: PUT and DELETE also failed browser preflight.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import main

REPO_ROOT = Path(__file__).resolve().parents[2]
HUB_API_KT = (
    REPO_ROOT / "spoke_kt" / "app" / "src" / "main" / "java" / "com" / "pathfindergod" / "spoke" / "data" / "network" / "HubApi.kt"
)
OPENAPI_YAML = REPO_ROOT / "shared" / "openapi.yaml"

_ANNOTATION = re.compile(r'@(GET|POST|PUT|DELETE|PATCH)\(\s*"([^"]+)"\s*\)')
_PARAM = re.compile(r"\{[^}]+\}")


def _norm(path: str) -> str:
    return _PARAM.sub("{}", "/" + path.lstrip("/"))


def _app_calls() -> list[tuple[str, str]]:
    return [(m, _norm(p)) for m, p in _ANNOTATION.findall(HUB_API_KT.read_text(encoding="utf-8"))]


def _hub_routes() -> set[tuple[str, str]]:
    found: set[tuple[str, str]] = set()
    for route in main.app.routes:
        contexts = route.effective_route_contexts() if hasattr(route, "effective_route_contexts") else [route]
        for ctx in contexts:
            path = getattr(ctx, "path", None) or getattr(route, "path", None)
            methods = getattr(ctx, "methods", None) or getattr(route, "methods", None) or set()
            if path:
                for method in methods:
                    found.add((method, _norm(path)))
    return found


def _openapi_paths() -> set[str]:
    paths = set()
    in_paths = False
    for line in OPENAPI_YAML.read_text(encoding="utf-8").splitlines():
        if line.startswith("paths:"):
            in_paths = True
            continue
        if in_paths and line and not line.startswith(" "):
            break
        m = re.match(r"^  (/[^:]*):\s*$", line)
        if in_paths and m:
            paths.add(_norm(m.group(1)))
    return paths


def test_app_route_list_is_parsed():
    calls = _app_calls()
    assert len(calls) >= 20, calls
    assert ("GET", "/campaign/list") in calls


def test_every_app_call_exists_on_the_hub():
    routes = _hub_routes()
    misses = [f"{m} {p}" for m, p in _app_calls() if (m, p) not in routes]
    assert not misses, "App calls with no hub route:\n" + "\n".join(misses)


def test_every_app_call_is_in_the_shared_contract():
    paths = _openapi_paths()
    misses = sorted({p for _, p in _app_calls() if p not in paths})
    assert not misses, "App paths missing from shared/openapi.yaml:\n" + "\n".join(misses)


@pytest.mark.parametrize("method", ["PUT", "DELETE"])
def test_cors_preflight_allows_put_and_delete(method):
    client = TestClient(main.app)
    response = client.options(
        "/api/homebrew/entities/1",
        headers={"Origin": "http://localhost:8000", "Access-Control-Request-Method": method},
    )
    assert response.status_code == 200
    assert method in response.headers["access-control-allow-methods"]
    assert response.headers.get("access-control-allow-origin") == "http://localhost:8000"
    assert "access-control-allow-credentials" not in response.headers


def test_cors_still_refuses_patch():
    client = TestClient(main.app)
    response = client.options(
        "/api/homebrew/entities/1",
        headers={"Origin": "http://localhost:8000", "Access-Control-Request-Method": "PATCH"},
    )
    assert response.status_code == 400


@pytest.mark.keyless
def test_keyless_loopback_lists_homebrew(loopback_client):
    assert loopback_client.get("/api/homebrew/entities").status_code == 200
