# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================
"""The published schema says which routes need the key.

WO-01 moved the key check to router-level dependencies, which FastAPI does not
describe in OpenAPI, so every route looked public in /openapi.json and in
shared/openapi.yaml. Generated clients read that to decide whether to send
X-API-Key. These checks keep the schema in step with the access policy.
"""

from __future__ import annotations

from app import main

PUBLIC_OPERATIONS = {("get", "/health"), ("get", "/version")}
HTTP_METHODS = {"get", "post", "put", "patch", "delete"}


def _schema() -> dict:
    main.app.openapi_schema = None
    return main.app.openapi()


def test_security_schemes_declared():
    schemes = _schema()["components"]["securitySchemes"]
    assert schemes["APIKeyHeader"] == {"type": "apiKey", "in": "header", "name": "X-API-Key"}
    assert schemes["HTTPBearer"] == {"type": "http", "scheme": "bearer"}


def test_guarded_operations_require_the_key():
    missing = []
    for path, operations in _schema()["paths"].items():
        for method, operation in operations.items():
            if method not in HTTP_METHODS or (method, path) in PUBLIC_OPERATIONS:
                continue
            names = {name for option in operation.get("security", []) for name in option}
            if "APIKeyHeader" not in names:
                missing.append(f"{method.upper()} {path}")
    assert missing == []


def test_public_operations_carry_no_security():
    paths = _schema()["paths"]
    for method, path in PUBLIC_OPERATIONS:
        assert "security" not in paths[path][method]


def test_campaign_list_is_guarded_in_schema():
    operation = _schema()["paths"]["/campaign/list"]["get"]
    assert {"APIKeyHeader": []} in operation["security"]
