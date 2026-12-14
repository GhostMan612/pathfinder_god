# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================
"""WO-10: the face's GET turn stream needs a token a foreign page can't see.

A top-level navigation carries the face cookie (SameSite=Lax) and no Origin
header, so without a token a link or redirect could take turns as the player.
GET /play must also stop creating a campaign as a side effect.
"""
from __future__ import annotations

import re
import sqlite3
from contextlib import closing

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_repo
from app.config import get_settings

TOKEN_RE = re.compile(r'data-csrf="([^"]+)"')


def _count(table: str) -> int:
    db = get_settings().data_dir / "campaign.db"
    if not db.exists():
        return 0
    with closing(sqlite3.connect(db)) as conn:
        try:
            return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        except sqlite3.OperationalError:
            return 0


def _seed() -> int:
    get_repo.cache_clear()
    repo = get_repo()
    campaign = repo.create_campaign("CSRF CAMPAIGN", "2e")
    repo.ensure_solo_state(campaign.id)
    return campaign.id


def _page_token(client: TestClient, campaign_id: int) -> str:
    page = client.get(f"/play?campaign_id={campaign_id}")
    assert page.status_code == 200, page.text
    match = TOKEN_RE.search(page.text)
    assert match, "turn form carries no data-csrf"
    return match.group(1)


def _stream(client: TestClient, campaign_id: int, **extra):
    headers = extra.pop("headers", None)
    params = {"campaign_id": campaign_id, "action": "I look around.", "seed": 3}
    params.update(extra)
    return client.get("/play/turn/stream", params=params, headers=headers)


@pytest.mark.keyless
def test_stream_without_token_is_refused_and_takes_no_turn(loopback_client):
    campaign_id = _seed()
    before = _count("turns")
    response = _stream(loopback_client, campaign_id)
    assert response.status_code == 403
    assert _count("turns") == before


@pytest.mark.keyless
def test_stream_with_matching_cookie_and_token_runs(loopback_client):
    campaign_id = _seed()
    token = _page_token(loopback_client, campaign_id)
    response = _stream(loopback_client, campaign_id, csrf=token)
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/event-stream")
    assert "event: start" in response.text
    assert "event: end" in response.text


@pytest.mark.keyless
def test_cross_site_fetch_is_refused_even_with_a_valid_token(loopback_client):
    campaign_id = _seed()
    token = _page_token(loopback_client, campaign_id)
    before = _count("turns")
    response = _stream(
        loopback_client, campaign_id, csrf=token, headers={"Sec-Fetch-Site": "cross-site"}
    )
    assert response.status_code == 403
    assert _count("turns") == before


@pytest.mark.keyless
def test_token_must_match_the_cookie(loopback_client):
    campaign_id = _seed()
    _page_token(loopback_client, campaign_id)
    before = _count("turns")
    response = _stream(loopback_client, campaign_id, csrf="not-the-cookie-value")
    assert response.status_code == 403
    assert _count("turns") == before


def test_keyed_session_also_needs_the_token(authenticated_client):
    campaign_id = _seed()
    assert _stream(authenticated_client, campaign_id).status_code == 403
    token = _page_token(authenticated_client, campaign_id)
    assert _stream(authenticated_client, campaign_id, csrf=token).status_code == 200


def test_csrf_cookie_is_strict_httponly_and_scoped_to_play(authenticated_client):
    campaign_id = _seed()
    page = authenticated_client.get(f"/play?campaign_id={campaign_id}")
    cookies = [
        value for key, value in page.headers.multi_items() if key.lower() == "set-cookie"
    ]
    csrf_cookie = next(c for c in cookies if c.startswith("pf_face_csrf="))
    lowered = csrf_cookie.lower()
    assert "httponly" in lowered
    assert "samesite=strict" in lowered
    assert "path=/play" in lowered
    # The token is its own cookie, never the face session cookie's value.
    token = TOKEN_RE.search(page.text).group(1)
    assert authenticated_client.cookies.get("pfgod_face") != token


def test_a_second_tab_keeps_the_same_token(authenticated_client):
    campaign_id = _seed()
    first = _page_token(authenticated_client, campaign_id)
    second = _page_token(authenticated_client, campaign_id)
    assert first == second
    assert _stream(authenticated_client, campaign_id, csrf=first).status_code == 200


@pytest.mark.keyless
def test_play_on_an_empty_database_creates_nothing(loopback_client):
    get_repo.cache_clear()
    assert _count("campaigns") == 0
    page = loopback_client.get("/play")
    assert page.status_code == 200, page.text
    assert _count("campaigns") == 0
    assert 'hx-post="/play/campaigns"' in page.text
    assert 'id="turn-form"' not in page.text


def test_face_js_sends_the_token(authenticated_client):
    script = authenticated_client.get("/play/static/face.js").text
    assert "csrf" in script
    assert "dataset.csrf" in script
