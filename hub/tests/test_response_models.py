# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================
"""Allow-listed response models (M6-API + N2).

GET /party used to return SELECT * rows verbatim — including the internal
sync tokens idempotency_key / idempotency_hash — and GET /npcs dumped every
dataclass field via dict(npc.__dict__), including the internal location_id
FK. These tests pin the wire shape: only the allow-listed fields appear,
and a junk/internal column added to the table afterwards never leaks.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app import main
from app.api.deps import get_repo
from app.db.repository import CampaignRepository

PARTY_KEYS = {
    "id",
    "campaign_id",
    "uuid",
    "name",
    "player_name",
    "class",
    "level",
    "ancestry",
    "background",
    "stats",
    "revision",
    "created_at",
    "updated_at",
}

NPC_KEYS = {
    "id",
    "campaign_id",
    "name",
    "alias",
    "role",
    "level",
    "ancestry",
    "class",
    "disposition",
    "notes",
    "first_seen_session",
    "last_seen_session",
}

FORBIDDEN = {"idempotency_key", "idempotency_hash", "stats_json", "location_id"}


@pytest.fixture
def repo(tmp_path):
    instance = CampaignRepository(str(tmp_path / "campaign.db"))
    instance.get_or_create_campaign(1, "Campaign 1")
    return instance


@pytest.fixture
def authed_client(repo):
    main.app.dependency_overrides[get_repo] = lambda: repo
    client = TestClient(main.app, base_url="http://127.0.0.1:8000")
    client.headers["X-API-Key"] = "pfg_test_key_12345"
    yield client
    main.app.dependency_overrides.clear()


def _sync_member(repo, **overrides):
    payload = {
        "campaign_id": 1,
        "uuid": "uuid-hero-1",
        "name": "Valeros",
        "player_name": "Player 1",
        "class_": "Fighter",
        "level": 2,
        "ancestry": "Human",
        "background": "Warrior",
        "stats": {"hp": 20, "ac": 18},
        "expected_revision": None,
        "idempotency_key": "idemp-1",
    }
    payload.update(overrides)
    return repo.sync_party_member(**payload)


def test_party_response_is_allow_listed(authed_client, repo):
    _sync_member(repo)
    for path in ("/campaign/party", "/campaign/1/party"):
        r = authed_client.get(path, params={"campaign_id": 1} if "1/party" not in path else None)
        assert r.status_code == 200, r.text
        body = r.json()
        assert len(body) == 1
        member = body[0]
        assert set(member) == PARTY_KEYS
        assert not (set(member) & FORBIDDEN)
        assert member["name"] == "Valeros"
        assert member["class"] == "Fighter"
        assert member["level"] == 2
        assert member["stats"] == {"hp": 20, "ac": 18}
        assert member["revision"] == 1


def test_party_junk_column_does_not_leak(authed_client, repo):
    """Regression: a column added to party_members after the fix (the old
    SELECT * would have served it) must never appear on the wire."""
    _sync_member(repo)
    with repo._conn() as conn:
        conn.execute("ALTER TABLE party_members ADD COLUMN junk_col TEXT")
        conn.execute(
            "UPDATE party_members SET junk_col = 'JUNK-SECRET' WHERE name = 'Valeros'"
        )
    r = authed_client.get("/campaign/party", params={"campaign_id": 1})
    assert r.status_code == 200, r.text
    member = r.json()[0]
    assert "junk_col" not in member
    assert "JUNK-SECRET" not in r.text
    assert set(member) == PARTY_KEYS


def test_npcs_response_is_allow_listed(authed_client, repo):
    location_id = repo.upsert_location(1, "Sample Tavern")
    repo.upsert_npc(
        campaign_id=1,
        name="Sample Innkeeper",
        alias="Innkeep",
        role="ally",
        level=3,
        ancestry="Human",
        class_="Expert",
        location_id=location_id,
        disposition="friendly",
        notes="Keeps the good ale.",
    )
    r = authed_client.get("/campaign/npcs", params={"campaign_id": 1})
    assert r.status_code == 200, r.text
    body = r.json()
    assert len(body) == 1
    npc = body[0]
    assert set(npc) == NPC_KEYS
    assert not (set(npc) & FORBIDDEN)
    assert "class_" not in npc
    assert npc["class"] == "Expert"
    assert npc["name"] == "Sample Innkeeper"


def test_post_party_and_npcs_return_id_name_only(authed_client):
    r = authed_client.post(
        "/campaign/party",
        params={"campaign_id": 1},
        json={"name": "Seoni", "level": 1, "stats": {"hp": 12}},
    )
    assert r.status_code == 200, r.text
    assert set(r.json()) == {"id", "name"}
    assert r.json()["name"] == "Seoni"

    r = authed_client.post(
        "/campaign/npcs",
        params={"campaign_id": 1},
        json={"name": "Sample Guard", "role": "ally"},
    )
    assert r.status_code == 200, r.text
    assert set(r.json()) == {"id", "name"}


def test_campaign_state_party_is_allow_listed(authed_client, repo):
    _sync_member(repo)
    r = authed_client.get("/campaign", params={"campaign_id": 1})
    assert r.status_code == 200, r.text
    party = r.json()["party"]
    assert len(party) == 1
    assert set(party[0]) == PARTY_KEYS
    assert not (set(party[0]) & FORBIDDEN)


def test_sync_conflict_server_character_is_allow_listed(authed_client, repo):
    _sync_member(repo)
    r = authed_client.post(
        "/campaign/1/party/sync",
        json={
            "uuid": "uuid-hero-1",
            "name": "Valeros",
            "level": 2,
            "expected_revision": 99,
            "idempotency_key": "idemp-conflict",
        },
    )
    assert r.status_code == 409, r.text
    server_char = r.json()["detail"]["server_character"]
    assert server_char is not None
    assert server_char["name"] == "Valeros"
    assert server_char["stats"] == {"hp": 20, "ac": 18}
    assert not (set(server_char) & FORBIDDEN)


def test_missed_endpoints_are_typed(authed_client):
    r = authed_client.post(
        "/rules/missed",
        json={"queries": [{"q": "flanking", "edition": "2e"}]},
    )
    assert r.status_code == 200, r.text
    assert r.json() == {"queued": 1}

    r = authed_client.get("/rules/missed")
    assert r.status_code == 200, r.text
    body = r.json()
    assert set(body) == {"count", "misses"}
    assert body["count"] == 1
    assert set(body["misses"][0]) == {"ts", "query", "edition", "source"}
    assert body["misses"][0]["query"] == "flanking"


def test_version_is_typed(authed_client):
    r = authed_client.get("/version")
    assert r.status_code == 200, r.text
    assert set(r.json()) == {
        "version",
        "environment",
        "ollama_model",
        "python_version",
        "platform",
        "build_date",
    }


def test_homebrew_entities_are_allow_listed(authed_client):
    r = authed_client.post(
        "/api/homebrew/entities",
        json={
            "system": "2E",
            "category": "feat",
            "name": "Sample Power Attack",
            "level": 1,
            "traits": ["fighter"],
            "junk_field": "must-not-leak",
        },
    )
    assert r.status_code == 200, r.text
    created = r.json()
    assert set(created) == {
        "id",
        "system",
        "category",
        "slug",
        "name",
        "level",
        "rarity",
        "source_book",
        "license",
        "is_remaster",
        "mechanics_json",
        "raw_text",
        "traits",
        "created_at",
        "updated_at",
    }
    assert "junk_field" not in created

    r = authed_client.get("/api/homebrew/entities")
    assert r.status_code == 200, r.text
    assert len(r.json()) == 1
    assert set(r.json()[0]) == set(created)


def test_homebrew_overrides_are_typed(authed_client):
    r = authed_client.put(
        "/api/campaigns/camp-a/rule-overrides/2E:feat:power-attack",
        json={"override_mode": "DISABLE"},
    )
    assert r.status_code == 200, r.text
    assert set(r.json()) == {
        "campaign_id",
        "target_entity_id",
        "override_mode",
        "homebrew_entity_id",
        "patch_json",
        "notes",
        "created_at",
        "updated_at",
    }

    r = authed_client.get("/api/campaigns/camp-a/rule-overrides")
    assert r.status_code == 200, r.text
    assert len(r.json()) == 1

    r = authed_client.delete(
        "/api/campaigns/camp-a/rule-overrides/2E:feat:power-attack"
    )
    assert r.status_code == 200, r.text
    assert r.json() == {"deleted": True}
