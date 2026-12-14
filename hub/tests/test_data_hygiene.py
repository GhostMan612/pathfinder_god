# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================
"""WO-11: export allow-list, client IPs from the socket, no sys.path edits."""
from __future__ import annotations

import importlib
import json
import sys
from types import SimpleNamespace

from app import config
from app.api.deps import get_repo
from app.api.security import get_client_ip


def _request(peer: str, xff: str | None = None):
    headers = {} if xff is None else {"X-Forwarded-For": xff}
    return SimpleNamespace(headers=headers, client=SimpleNamespace(host=peer))


def _plant_party_member_with_sync_tokens() -> int:
    get_repo.cache_clear()
    repo = get_repo()
    campaign = repo.create_campaign("HYGIENE CAMPAIGN", "2e")
    repo.sync_party_member(
        campaign_id=campaign.id,
        uuid="uuid-hygiene-1",
        name="SAMPLE HERO",
        player_name="Player 1",
        class_="Fighter",
        level=2,
        ancestry="Human",
        background="Guard",
        stats={"hp": 22},
        expected_revision=None,
        idempotency_key="planted-idem-key-0001",
    )
    with repo._conn() as conn:
        row = conn.execute(
            "SELECT idempotency_key, idempotency_hash FROM party_members WHERE campaign_id = ?",
            (campaign.id,),
        ).fetchone()
    assert row["idempotency_key"] == "planted-idem-key-0001"
    assert row["idempotency_hash"]
    return campaign.id


def test_export_json_leaves_out_sync_tokens(authenticated_client):
    campaign_id = _plant_party_member_with_sync_tokens()
    response = authenticated_client.get("/campaign/export", params={"campaign_id": campaign_id})
    assert response.status_code == 200, response.text
    text = response.text
    assert "idempotency_key" not in text
    assert "idempotency_hash" not in text
    assert "planted-idem-key-0001" not in text
    body = response.json()
    member = body["party_members"][0]
    for field in ("uuid", "name", "class", "level", "stats_json", "revision"):
        assert field in member
    assert body["version"] == "1.0"


def test_import_still_accepts_an_old_export_with_sync_tokens(authenticated_client):
    campaign_id = _plant_party_member_with_sync_tokens()
    exported = authenticated_client.get(
        "/campaign/export", params={"campaign_id": campaign_id}
    ).json()
    # Shape of an export from before WO-11: the raw rows carried the tokens.
    for member in exported["party_members"]:
        member["idempotency_key"] = "old-export-key"
        member["idempotency_hash"] = "old-export-hash"
    exported.pop("exported_at", None)
    exported.pop("version", None)
    response = authenticated_client.post(
        "/campaign/import",
        params={"campaign_id": campaign_id, "replace_existing": "true"},
        content=json.dumps(exported),
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 200, response.text


def test_client_ip_ignores_forwarded_for_from_an_untrusted_peer():
    config.get_settings().trusted_proxies = ""
    assert get_client_ip(_request("192.168.50.77", "1.2.3.4")) == "192.168.50.77"


def test_client_ip_reads_rightmost_untrusted_hop_behind_a_trusted_proxy():
    config.get_settings().trusted_proxies = "127.0.0.1/32, 10.0.0.0/8"
    request = _request("127.0.0.1", "203.0.113.9, 198.51.100.4, 10.1.2.3")
    assert get_client_ip(request) == "198.51.100.4"


def test_client_ip_falls_back_to_peer_on_malformed_forwarded_for():
    config.get_settings().trusted_proxies = "127.0.0.1/32"
    assert get_client_ip(_request("127.0.0.1", "not-an-address")) == "127.0.0.1"


def test_client_ip_without_a_peer_is_unknown():
    request = SimpleNamespace(headers={"X-Forwarded-For": "1.2.3.4"}, client=None)
    assert get_client_ip(request) == "unknown"


def test_importing_fetch_one_leaves_sys_path_alone():
    sys.modules.pop("app.rag.fetch_one", None)
    before = list(sys.path)
    importlib.import_module("app.rag.fetch_one")
    assert sys.path == before
