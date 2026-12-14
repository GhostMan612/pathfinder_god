# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================
"""Campaign and character .db portability (schema version 1).

These tests build a real campaign with encounters/events/breadcrumbs, export a
standalone SQLite file, import it into a new campaign, and assert that ids were
remapped rather than copied. Corrupt and version-mismatched files are rejected.
Synthetic names only.
"""
from __future__ import annotations

import json
import sqlite3
import tempfile
from contextlib import closing
from datetime import datetime
from pathlib import Path

import pytest

from app.db.portability import (
    PortabilityError,
    _remap_id_list,
    _remap_json,
    export_campaign_db,
    export_character_db,
    import_campaign_db,
    import_character_db,
)
from app.db.repository import CampaignRepository


def _seed_campaign(repo: CampaignRepository, name: str = "SAMPLE CAMPAIGN"):
    campaign = repo.create_campaign(name)
    town = repo.upsert_location(campaign.id, "SAMPLE TOWN", type_="settlement")
    cave = repo.upsert_location(
        campaign.id,
        "SAMPLE CAVE",
        type_="dungeon",
        parent_name="SAMPLE TOWN",
    )
    repo.set_current_location(campaign.id, cave)
    npc_id = repo.upsert_npc(
        campaign.id, "SAMPLE MERCHANT", disposition="friendly"
    )
    item_id = repo.upsert_item(
        campaign.id,
        "SAMPLE SWORD",
        type_="weapon",
        level=1,
        holder_name="SAMPLE MERCHANT",
    )
    quest_id = repo.upsert_quest(
        campaign.id,
        "SAMPLE QUEST",
        giver_name="SAMPLE MERCHANT",
        objectives=[{"description": "Find the sample", "completed": False}],
        rewards=[{"description": "A sample reward"}],
    )
    repo.upsert_party_member(
        campaign.id,
        "SAMPLE HERO",
        player_name="SAMPLE PLAYER",
        class_="Fighter",
        level=3,
        stats={"equipment": [{"name": "SAMPLE SWORD"}]},
    )
    hero_id = repo.upsert_combatant(
        campaign.id, "SAMPLE HERO", kind="hero", hp=30, max_hp=30
    )
    repo.append_event(
        campaign.id,
        "sample_event",
        summary="The sample happened.",
        location_id=town,
        data={"npc_id": npc_id, "combatant_id": hero_id},
    )
    repo.upsert_location_edge(
        campaign.id, town, cave, kind="trail", travel_ticks=2
    )
    repo.save_session(
        campaign.id,
        1,
        "The party found the sample.",
        [{"fact": "The sample exists.", "category": "event"}],
        "SAMPLE RAW LOG",
    )
    repo.add_session_note(campaign.id, 1, "SAMPLE PROMPT", "SAMPLE RESPONSE")
    repo.add_decision(
        campaign.id,
        session_num=1,
        decision="Open the sample door.",
        made_by="SAMPLE HERO",
    )
    encounter = repo.create_encounter(
        campaign.id,
        "door",
        status="active",
        summary="SAMPLE DOOR",
        state={
            "locked": False,
            "key": None,
            "barred": False,
            "dc": None,
            "npc_id": npc_id,
            "combatant_id": hero_id,
        },
        location_id=cave,
    )
    repo.append_event(
        campaign.id,
        "sample_encounter",
        summary="The door appeared.",
        location_id=cave,
        encounter_id=encounter.id,
        data={"encounter_id": encounter.id, "item_id": item_id},
    )
    return {
        "campaign": campaign,
        "town": town,
        "cave": cave,
        "npc": npc_id,
        "item": item_id,
        "quest": quest_id,
        "hero": hero_id,
        "encounter": encounter,
    }


def test_export_campaign_db_is_standalone_and_remaps_campaign_id(
    tmp_path: Path, monkeypatch
) -> None:
    repo = CampaignRepository(str(tmp_path / "campaign.db"))
    seeded = _seed_campaign(repo)
    payload = export_campaign_db(repo, seeded["campaign"].id)
    path = tmp_path / "campaign_export.db"
    path.write_bytes(payload)

    with closing(sqlite3.connect(path)) as conn:
        conn.row_factory = sqlite3.Row
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        meta = {
            r["key"]: r["value"]
            for r in conn.execute("SELECT key, value FROM meta").fetchall()
        }
        assert meta["schema_version"] == "1"
        assert meta["exported_from"] == "SAMPLE CAMPAIGN"
        assert conn.execute("SELECT COUNT(*) FROM campaigns").fetchone()[0] == 1
        assert conn.execute("SELECT id FROM campaigns").fetchone()[0] == 1
        assert (
            conn.execute("SELECT COUNT(*) FROM encounters").fetchone()[0] == 1
        )
        assert conn.execute("SELECT COUNT(*) FROM campaign_events").fetchone()[0] == 3
        assert (
            conn.execute(
                "SELECT COUNT(*) FROM sessions_fts WHERE sessions_fts MATCH 'sample'"
            ).fetchone()[0]
            >= 1
        )


def test_campaign_db_round_trip_remaps_all_row_ids(tmp_path: Path) -> None:
    repo = CampaignRepository(str(tmp_path / "campaign.db"))
    seeded = _seed_campaign(repo)
    export_path = tmp_path / "campaign_export.db"
    export_path.write_bytes(export_campaign_db(repo, seeded["campaign"].id))

    result = import_campaign_db(repo, str(export_path), replace_existing=False)
    new_id = result["campaign_id"]
    assert new_id != seeded["campaign"].id
    assert result["name"] == "SAMPLE CAMPAIGN"

    state = repo.get_solo_state(new_id)
    assert state is not None
    assert state.current_location_id is not None
    assert state.current_location_id != seeded["cave"]
    assert repo.get_location(new_id, state.current_location_id).name == "SAMPLE CAVE"

    locations = {loc.name: loc.id for loc in repo.get_locations(new_id)}
    assert locations["SAMPLE CAVE"] != seeded["cave"]
    assert repo.get_location(new_id, locations["SAMPLE CAVE"]).parent_id == locations[
        "SAMPLE TOWN"
    ]

    npcs = repo.get_npcs(new_id)
    assert len(npcs) == 1
    assert npcs[0].name == "SAMPLE MERCHANT"
    assert npcs[0].id != seeded["npc"]

    items = repo.get_items(new_id)
    assert len(items) == 1
    assert items[0]["name"] == "SAMPLE SWORD"
    assert items[0]["holder_id"] == npcs[0].id
    assert items[0]["id"] != seeded["item"]

    encounters = repo.list_encounters(new_id)
    assert len(encounters) == 1
    assert encounters[0].id != seeded["encounter"]
    assert encounters[0].state["npc_id"] == npcs[0].id
    assert encounters[0].state["combatant_id"] is not None
    assert encounters[0].state["combatant_id"] != seeded["hero"]

    events = repo.list_events(new_id)
    assert len(events) == 3
    by_kind = {event.kind: event for event in events}
    assert by_kind["sample_event"].location_id == locations["SAMPLE TOWN"]
    assert by_kind["sample_encounter"].encounter_id == encounters[0].id
    assert by_kind["sample_encounter"].data["encounter_id"] == encounters[0].id
    assert by_kind["sample_encounter"].data["item_id"] == items[0]["id"]

    edges = repo.get_location_edges(new_id)
    assert len(edges) == 1
    assert edges[0].from_location_id == locations["SAMPLE TOWN"]
    assert edges[0].to_location_id == locations["SAMPLE CAVE"]
    assert edges[0].travel_ticks == 2

    assert len(repo.get_party(new_id)) == 1
    assert repo.get_party(new_id)[0]["name"] == "SAMPLE HERO"
    assert len(repo.get_combatants(new_id)) == 1
    assert repo.get_combatants(new_id)[0].name == "SAMPLE HERO"
    assert len(repo.get_session_notes(new_id)) == 1
    with repo._conn() as conn:
        assert (
            conn.execute(
                "SELECT COUNT(*) FROM player_decisions WHERE campaign_id = ?",
                (new_id,),
            ).fetchone()[0]
            == 1
        )


def test_campaign_db_import_replace_existing(tmp_path: Path) -> None:
    repo = CampaignRepository(str(tmp_path / "campaign.db"))
    seeded = _seed_campaign(repo)
    export_path = tmp_path / "campaign_export.db"
    export_path.write_bytes(export_campaign_db(repo, seeded["campaign"].id))
    target = repo.create_campaign("REPLACE ME")
    repo.upsert_location(target.id, "OLD LOCATION", type_="other")

    result = import_campaign_db(
        repo, str(export_path), campaign_id=target.id, replace_existing=True
    )

    assert result["campaign_id"] == target.id
    assert result["replaced"] is True
    names = {loc.name for loc in repo.get_locations(target.id)}
    assert names == {"SAMPLE TOWN", "SAMPLE CAVE"}


def test_campaign_db_import_rejects_version_mismatch(tmp_path: Path) -> None:
    repo = CampaignRepository(str(tmp_path / "campaign.db"))
    seeded = _seed_campaign(repo)
    export_path = tmp_path / "campaign_export.db"
    export_path.write_bytes(export_campaign_db(repo, seeded["campaign"].id))
    with closing(sqlite3.connect(export_path)) as conn:
        conn.execute("UPDATE meta SET value = '999' WHERE key = 'schema_version'")
        conn.commit()

    with pytest.raises(PortabilityError, match="schema version"):
        import_campaign_db(repo, str(export_path), replace_existing=False)


def test_campaign_db_import_rejects_corrupt_file(tmp_path: Path) -> None:
    repo = CampaignRepository(str(tmp_path / "campaign.db"))
    bad = tmp_path / "bad.db"
    bad.write_bytes(b"this is not sqlite")

    with pytest.raises(PortabilityError):
        import_campaign_db(repo, str(bad), replace_existing=False)


def test_campaign_db_import_rejects_meta_less_file(tmp_path: Path) -> None:
    repo = CampaignRepository(str(tmp_path / "campaign.db"))
    seeded = _seed_campaign(repo)
    export_path = tmp_path / "campaign_export.db"
    export_path.write_bytes(export_campaign_db(repo, seeded["campaign"].id))
    with closing(sqlite3.connect(export_path)) as conn:
        conn.execute("DROP TABLE meta")
        conn.commit()

    # A missing meta table must be a clean PortabilityError, not a raw
    # sqlite3.OperationalError from the SELECT.
    with pytest.raises(PortabilityError, match="meta"):
        import_campaign_db(repo, str(export_path), replace_existing=False)


def test_character_export_matches_name_as_whole_word(tmp_path: Path) -> None:
    repo = CampaignRepository(str(tmp_path / "campaign.db"))
    campaign = repo.create_campaign("SAMPLE CAMPAIGN")
    repo.upsert_party_member(campaign.id, "Al")
    repo.upsert_item(
        campaign.id, "SAMPLE ALWAYS BLADE", notes="also carried always"
    )
    repo.upsert_item(
        campaign.id, "SAMPLE AL BLADE", notes="claimed by Al after the fight"
    )
    repo.insert_session_notes(
        campaign.id,
        [
            (1, "gm", "Al was here"),
            (1, "gm", "also ran the whole way"),
        ],
    )

    payload = export_character_db(repo, campaign.id, "Al")
    character_path = tmp_path / "al.db"
    character_path.write_bytes(payload)

    with closing(sqlite3.connect(character_path)) as conn:
        item_names = [
            row[0] for row in conn.execute("SELECT name FROM items").fetchall()
        ]
        note_contents = [
            row[0]
            for row in conn.execute("SELECT content FROM session_notes").fetchall()
        ]
    # "Al" as a whole word matches; "also" / "always" must not.
    assert item_names == ["SAMPLE AL BLADE"]
    assert note_contents == ["Al was here"]


def test_remap_json_nulls_unmapped_refs() -> None:
    maps = {"npcs": {5: 9}, "combatants": {1: 10, 2: 20}}
    assert _remap_json({"npc_id": 5}, maps) == {"npc_id": 9}
    assert _remap_json({"npc_id": 99}, maps) == {"npc_id": None}
    assert _remap_json({"npc_id": "5"}, maps) == {"npc_id": "9"}
    assert _remap_json({"npc_id": "99"}, maps) == {"npc_id": None}
    assert _remap_json({"combatant_ids": [1, 2, 99]}, maps) == {
        "combatant_ids": [10, 20]
    }
    assert _remap_json({"note": "nothing to remap"}, maps) == {
        "note": "nothing to remap"
    }
    assert _remap_id_list("[1, 2, 99]", maps["combatants"]) == "[10, 20]"
    assert _remap_id_list(None, maps["combatants"]) is None


def test_character_db_round_trip_and_conflict_rejection(tmp_path: Path) -> None:
    repo = CampaignRepository(str(tmp_path / "campaign.db"))
    seeded = _seed_campaign(repo)
    payload = export_character_db(repo, seeded["campaign"].id, "SAMPLE HERO")
    character_path = tmp_path / "hero.db"
    character_path.write_bytes(payload)

    with closing(sqlite3.connect(character_path)) as conn:
        assert conn.execute("SELECT COUNT(*) FROM party_members").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM combatants").fetchone()[0] == 1
        meta = {
            r[0]: r[1] for r in conn.execute("SELECT key, value FROM meta")
        }
        assert meta["exported_from"] == "SAMPLE HERO"

    target = repo.create_campaign("TARGET CAMPAIGN")
    result = import_character_db(repo, target.id, str(character_path))
    assert result["name"] == "SAMPLE HERO"
    assert result["party_member_id"] is not None
    assert result["combatant_id"] is not None
    assert repo.get_party(target.id)[0]["name"] == "SAMPLE HERO"
    heroes = [c for c in repo.get_combatants(target.id) if c.kind == "hero"]
    assert len(heroes) == 1

    with pytest.raises(PortabilityError, match="already exists"):
        import_character_db(repo, target.id, str(character_path))


def test_character_db_preserves_item_ownership(tmp_path: Path) -> None:
    repo = CampaignRepository(str(tmp_path / "campaign.db"))
    campaign = repo.create_campaign("SAMPLE CAMPAIGN")
    repo.upsert_npc(campaign.id, "Al", disposition="friendly")
    repo.upsert_party_member(campaign.id, "Al", player_name="SAMPLE PLAYER")
    repo.upsert_item(campaign.id, "AL BLADE", type_="weapon", holder_name="Al")
    repo.upsert_item(campaign.id, "AL CHARM", type_="other", notes="a gift for Al")

    payload = export_character_db(repo, campaign.id, "Al")
    character_path = tmp_path / "al.db"
    character_path.write_bytes(payload)

    with closing(sqlite3.connect(character_path)) as conn:
        npc_rows = conn.execute("SELECT id, name FROM npcs").fetchall()
        assert len(npc_rows) == 1 and npc_rows[0][1] == "Al"
        file_npc_id = npc_rows[0][0]
        items = {
            row[0]: row[1]
            for row in conn.execute("SELECT name, holder_id FROM items").fetchall()
        }
        # The blade keeps its holder (the npc travels in the file); the
        # charm was only matched by its notes, so its holder is null.
        assert items["AL BLADE"] == file_npc_id
        assert items["AL CHARM"] is None

    target = repo.create_campaign("TARGET CAMPAIGN")
    result = import_character_db(repo, target.id, str(character_path))
    assert result["npc_id"] is not None

    with closing(sqlite3.connect(repo.db_path)) as conn:
        npc_id = conn.execute(
            "SELECT id FROM npcs WHERE campaign_id = ? AND name = ?",
            (target.id, "Al"),
        ).fetchone()[0]
        assert npc_id == result["npc_id"]
        holders = {
            row[0]: row[1]
            for row in conn.execute(
                "SELECT name, holder_id FROM items WHERE campaign_id = ?",
                (target.id,),
            ).fetchall()
        }
        assert holders["AL BLADE"] == npc_id
        assert holders["AL CHARM"] is None


@pytest.mark.asyncio
async def test_json_campaign_export_import_round_trip(authenticated_client) -> None:
    from app.api.deps import get_repo

    get_repo.cache_clear()
    repo = get_repo()
    seeded = _seed_campaign(repo, "JSON CAMPAIGN")

    # OD-A: the round trip must also carry the solo-play tables — one turn
    # and a combat-phase solo state that points at the seeded hero.
    repo.record_turn(
        seeded["campaign"].id,
        3,
        "SAMPLE HERO",
        "attacks",
        "The hero swings at the goblin.",
        outcome={"hit": True},
        dice=[{"sides": 20, "result": 17}],
    )
    repo.update_solo_state(
        seeded["campaign"].id,
        phase="combat",
        round_num=2,
        active_combatant_id=seeded["hero"],
        turn_order=[seeded["hero"]],
        world_tick=7,
    )

    export_response = authenticated_client.get(
        f"/campaign/export?campaign_id={seeded['campaign'].id}"
    )
    assert export_response.status_code == 200, export_response.text
    exported = export_response.json()
    assert exported["campaign"]["name"] == "JSON CAMPAIGN"
    assert len(exported["party"]) == 1
    assert len(exported["items"]) == 1
    assert len(exported["quests"]) == 1
    assert len(exported["decisions"]) == 1
    assert len(exported["encounters"]) == 1
    assert len(exported["campaign_events"]) == 3
    assert len(exported["location_edges"]) == 1
    assert len(exported["combatants"]) == 1
    assert len(exported["campaign_turns"]) == 1
    assert len(exported["solo_state"]) == 1

    target = repo.create_campaign("JSON TARGET")
    import_response = authenticated_client.post(
        f"/campaign/import?campaign_id={target.id}&replace_existing=true",
        json=exported,
    )
    assert import_response.status_code == 200, import_response.text
    assert repo.get_party(target.id)[0]["name"] == "SAMPLE HERO"
    assert len(repo.get_items(target.id)) == 1
    assert len(repo.get_locations(target.id)) == 2
    with repo._conn() as conn:
        assert (
            conn.execute(
                "SELECT COUNT(*) FROM quests WHERE campaign_id = ?",
                (target.id,),
            ).fetchone()[0]
            == 1
        )
        # Solo-play tables survive with ids remapped to the target rows:
        # locations/npcs/items by name, combatants/encounters by insert.
        new_town = conn.execute(
            "SELECT id FROM locations WHERE campaign_id = ? AND name = 'SAMPLE TOWN'",
            (target.id,),
        ).fetchone()[0]
        new_cave = conn.execute(
            "SELECT id FROM locations WHERE campaign_id = ? AND name = 'SAMPLE CAVE'",
            (target.id,),
        ).fetchone()[0]
        new_hero = conn.execute(
            "SELECT id FROM combatants WHERE campaign_id = ? AND name = 'SAMPLE HERO'",
            (target.id,),
        ).fetchone()[0]
        new_npc = conn.execute(
            "SELECT id FROM npcs WHERE campaign_id = ? AND name = 'SAMPLE MERCHANT'",
            (target.id,),
        ).fetchone()[0]
        new_item = conn.execute(
            "SELECT id FROM items WHERE campaign_id = ? AND name = 'SAMPLE SWORD'",
            (target.id,),
        ).fetchone()[0]
        encounter = conn.execute(
            "SELECT * FROM encounters WHERE campaign_id = ?", (target.id,)
        ).fetchone()
        assert encounter is not None
        assert encounter["kind"] == "door"
        assert encounter["status"] == "active"
        assert encounter["summary"] == "SAMPLE DOOR"
        assert encounter["location_id"] == new_cave
        encounter_state = json.loads(encounter["state_json"])
        assert encounter_state["npc_id"] == new_npc
        assert encounter_state["combatant_id"] == new_hero
        events = conn.execute(
            "SELECT * FROM campaign_events WHERE campaign_id = ? ORDER BY tick, id",
            (target.id,),
        ).fetchall()
        assert len(events) == 3
        assert json.loads(events[0]["data_json"]) == {
            "npc_id": new_npc,
            "combatant_id": new_hero,
        }
        assert events[0]["location_id"] == new_town
        created = next(e for e in events if e["kind"] == "encounter_created")
        assert created["location_id"] == new_cave
        enc_event = next(e for e in events if e["kind"] == "sample_encounter")
        assert enc_event["encounter_id"] == encounter["id"]
        assert enc_event["location_id"] == new_cave
        assert json.loads(enc_event["data_json"]) == {
            "encounter_id": encounter["id"],
            "item_id": new_item,
        }
        edge = conn.execute(
            "SELECT * FROM location_edges WHERE campaign_id = ?", (target.id,)
        ).fetchone()
        assert edge is not None
        assert (edge["from_location_id"], edge["to_location_id"]) == (new_town, new_cave)
        assert edge["travel_ticks"] == 2
        combatant = conn.execute(
            "SELECT * FROM combatants WHERE campaign_id = ?", (target.id,)
        ).fetchone()
        assert combatant is not None
        assert combatant["kind"] == "hero"
        assert combatant["hp"] == 30
        assert combatant["max_hp"] == 30
        turn = conn.execute(
            "SELECT * FROM campaign_turns WHERE campaign_id = ?", (target.id,)
        ).fetchone()
        assert turn is not None
        assert turn["turn_num"] == 3
        assert turn["actor"] == "SAMPLE HERO"
        assert turn["action"] == "attacks"
        assert json.loads(turn["outcome_json"]) == {"hit": True}
        assert json.loads(turn["dice_json"]) == [{"sides": 20, "result": 17}]
        state = conn.execute(
            "SELECT * FROM solo_state WHERE campaign_id = ?", (target.id,)
        ).fetchone()
        assert state is not None
        assert state["phase"] == "combat"
        assert state["round_num"] == 2
        assert state["current_location_id"] == new_cave
        assert state["active_combatant_id"] == new_hero
        assert json.loads(state["turn_order_json"]) == [new_hero]
        assert state["world_tick"] == 7


@pytest.mark.asyncio
async def test_export_and_backup_missing_campaign_404(authenticated_client) -> None:
    """OD-D: /export and /backup 404 for an unknown campaign id — and must
    not create the campaign they were asked for (OD-M5)."""
    from app.api.deps import get_repo

    get_repo.cache_clear()
    repo = get_repo()
    assert not repo.campaign_exists(424242)

    export_response = authenticated_client.get("/campaign/export?campaign_id=424242")
    assert export_response.status_code == 404, export_response.text
    assert export_response.json()["detail"] == "no campaign 424242"

    backup_response = authenticated_client.get("/campaign/backup?campaign_id=424242")
    assert backup_response.status_code == 404, backup_response.text
    assert backup_response.json()["detail"] == "no campaign 424242"

    assert not repo.campaign_exists(424242)


@pytest.mark.asyncio
async def test_backup_unserializable_row_503(authenticated_client) -> None:
    """OD-D: a row holding a value json.dumps cannot encode (a BLOB where
    TEXT belongs) is a clean 503 on /backup, not a 500 with a traceback."""
    from app.api.deps import get_repo

    get_repo.cache_clear()
    repo = get_repo()
    seeded = _seed_campaign(repo, "BACKUP 503 CAMPAIGN")
    repo.insert_session_notes(seeded["campaign"].id, [(1, "gm", "CLEAN NOTE")])
    with repo._conn() as conn:
        conn.execute(
            "UPDATE session_notes SET content = ? WHERE campaign_id = ?",
            (b"\x00\x01not-utf8", seeded["campaign"].id),
        )

    backup_response = authenticated_client.get(
        f"/campaign/backup?campaign_id={seeded['campaign'].id}"
    )
    assert backup_response.status_code == 503, backup_response.text
    assert (
        backup_response.json()["detail"] == "Campaign export could not be serialized."
    )


@pytest.mark.asyncio
async def test_campaign_db_routes(authenticated_client, tmp_path: Path) -> None:
    from app.api.deps import get_repo

    get_repo.cache_clear()
    repo = get_repo()
    seeded = _seed_campaign(repo, "ROUTE CAMPAIGN")

    export_response = authenticated_client.get(
        f"/campaign/export-db?campaign_id={seeded['campaign'].id}"
    )
    assert export_response.status_code == 200, export_response.text
    assert export_response.headers["content-type"].startswith(
        "application/x-sqlite3"
    )
    assert export_response.content.startswith(b"SQLite format 3")

    import_response = authenticated_client.post(
        "/campaign/import-db",
        params={"replace_existing": "false"},
        files={
            "file": (
                "campaign.db",
                export_response.content,
                "application/x-sqlite3",
            )
        },
    )
    assert import_response.status_code == 200, import_response.text
    body = import_response.json()
    assert body["campaign_id"] != seeded["campaign"].id
    state = repo.get_campaign_state(body["campaign_id"])
    assert state["party"][0]["name"] == "SAMPLE HERO"

    char_response = authenticated_client.get(
        f"/campaign/{seeded['campaign'].id}/characters/SAMPLE HERO/export-db"
    )
    assert char_response.status_code == 200, char_response.text
    assert char_response.content.startswith(b"SQLite format 3")

    target = repo.create_campaign("CHARACTER TARGET")
    char_import = authenticated_client.post(
        f"/campaign/{target.id}/characters/import-db",
        files={
            "file": (
                "hero.db",
                char_response.content,
                "application/x-sqlite3",
            )
        },
    )
    assert char_import.status_code == 200, char_import.text
    assert char_import.json()["name"] == "SAMPLE HERO"


# ---------------------------------------------------------------------------
# OD-E — export contract tests / golden fixture (audit #22 companion audit
# #21, OD-m10..m13). OD-A (full 15-table JSON export) and OD-D (404 on
# unknown campaign, 503 on unserializable rows) already landed on main
# with the round-trip test above, so the golden contract below pins the
# COMPLETE shape, not the old lossy one. The golden fixture is asserted
# in-test (key set + row counts + pinned values) rather than as a
# committed payload file: a committed export document would have to be
# hand-authored without running the code, and a mismatch would fail CI
# for the wrong reason. If a file artifact is wanted later, generate it
# from a passing run and commit the output verbatim.
# ---------------------------------------------------------------------------

#: The complete JSON export contract (OD-m10): 10 original keys + the six
#: OD-A tables + the two envelope keys. Any future table added to the
#: export must update this set deliberately — a silent key change fails.
GOLDEN_JSON_KEYS = {
    "campaign",
    "party",
    "npcs",
    "locations",
    "items",
    "quests",
    "sessions",
    "party_members",
    "notes",
    "decisions",
    "encounters",
    "campaign_events",
    "location_edges",
    "combatants",
    "campaign_turns",
    "solo_state",
    "exported_at",
    "version",
}

#: Row counts the fixed seed below must produce in the JSON export.
#: Mirrors the round-trip test's seed plus one turn and a combat-phase
#: solo state.
GOLDEN_JSON_COUNTS = {
    "party": 1,
    "npcs": 1,
    "locations": 2,
    "items": 1,
    "quests": 1,
    "sessions": 1,
    "party_members": 1,
    "notes": 1,
    "decisions": 1,
    "encounters": 1,
    "campaign_events": 3,
    "location_edges": 1,
    "combatants": 1,
    "campaign_turns": 1,
    "solo_state": 1,
}

#: Row counts the same seed must produce in the standalone .db export
#: (campaign_id remapped to 1). The three homebrew tables and the FTS5
#: shadow tables are asserted by presence only where noted: the seed
#: never touches homebrew, and the shadow-table set is a SQLite FTS5
#: internal.
GOLDEN_DB_COUNTS = {
    "campaigns": 1,
    "sessions": 1,
    "npcs": 1,
    "locations": 2,
    "items": 1,
    "quests": 1,
    "player_decisions": 1,
    "party_members": 1,
    "session_notes": 1,
    "combatants": 1,
    "campaign_turns": 1,
    "solo_state": 1,
    "encounters": 1,
    "location_edges": 1,
    "campaign_events": 3,
    "homebrew_entities": 0,
    "homebrew_traits": 0,
    "campaign_rule_overrides": 0,
}


def _seed_golden_campaign(repo: CampaignRepository) -> dict:
    """The golden seed: _seed_campaign plus one turn and a combat-phase
    solo state, exactly as the JSON round-trip test builds it."""
    seeded = _seed_campaign(repo, "GOLDEN CAMPAIGN")
    repo.record_turn(
        seeded["campaign"].id,
        3,
        "SAMPLE HERO",
        "attacks",
        "The hero swings at the goblin.",
        outcome={"hit": True},
        dice=[{"sides": 20, "result": 17}],
    )
    repo.update_solo_state(
        seeded["campaign"].id,
        phase="combat",
        round_num=2,
        active_combatant_id=seeded["hero"],
        turn_order=[seeded["hero"]],
        world_tick=7,
    )
    # The seed's add_session_note appends to sessions.raw_log, NOT to the
    # session_notes table (sessions_repo.add_session_note) — so the golden
    # seed needs one real session_notes row, or the notes export path
    # carries nothing and the golden counts would pin an empty table.
    repo.insert_session_notes(
        seeded["campaign"].id, [(1, "gm", "SAMPLE SESSION NOTE")]
    )
    return seeded


@pytest.mark.asyncio
async def test_json_export_golden_keyset_and_counts(authenticated_client) -> None:
    """OD-m10: the JSON export carries the complete 15-table contract —
    the key set and the per-table row counts for the fixed golden seed.
    A regression that drops a table (the OD-M1 six-table loss) fails here
    before it can reach a restore."""
    from app.api.deps import get_repo

    get_repo.cache_clear()
    repo = get_repo()
    seeded = _seed_golden_campaign(repo)

    response = authenticated_client.get(
        f"/campaign/export?campaign_id={seeded['campaign'].id}"
    )
    assert response.status_code == 200, response.text
    exported = response.json()
    assert set(exported.keys()) == GOLDEN_JSON_KEYS
    assert exported["version"] == "1.0"
    # exported_at is a stamp, not data: it must parse, and its value is
    # covered by the determinism test, not pinned here.
    datetime.fromisoformat(exported["exported_at"])
    for key, count in GOLDEN_JSON_COUNTS.items():
        assert len(exported[key]) == count, key
    # Pinned values, not just counts: the encounter, the turn, and the
    # solo state must be the seeded ones.
    assert exported["encounters"][0]["summary"] == "SAMPLE DOOR"
    assert exported["campaign_turns"][0]["turn_num"] == 3
    assert exported["campaign_turns"][0]["actor"] == "SAMPLE HERO"
    assert exported["solo_state"][0]["phase"] == "combat"
    assert exported["solo_state"][0]["world_tick"] == 7


@pytest.mark.asyncio
async def test_json_export_deterministic(authenticated_client) -> None:
    """OD-m11: exporting the same campaign twice yields byte-identical
    JSON once the `exported_at` stamp is scrubbed. Two exports that
    disagree mean an unstable ORDER BY (or a clock leak) somewhere in
    the export path."""
    from app.api.deps import get_repo

    get_repo.cache_clear()
    repo = get_repo()
    seeded = _seed_golden_campaign(repo)

    url = f"/campaign/export?campaign_id={seeded['campaign'].id}"
    first = authenticated_client.get(url)
    second = authenticated_client.get(url)
    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    first_json = first.json()
    second_json = second.json()
    for payload in (first_json, second_json):
        # Both stamps must parse — scrubbing a garbage stamp would hide
        # a real defect.
        datetime.fromisoformat(payload.pop("exported_at"))
    assert first_json == second_json


def test_export_db_golden_manifest(tmp_path: Path) -> None:
    """OD-m10 (.db half): the standalone export contains every required
    table plus meta/session_embeddings/homebrew/FTS, passes
    integrity_check, and carries the golden row counts with the campaign
    remapped to id 1. The six-table loss would fail here as well as in
    the JSON golden test."""
    repo = CampaignRepository(str(tmp_path / "campaign.db"))
    seeded = _seed_golden_campaign(repo)
    payload = export_campaign_db(repo, seeded["campaign"].id)
    assert payload.startswith(b"SQLite format 3")
    path = tmp_path / "golden_export.db"
    path.write_bytes(payload)

    with closing(sqlite3.connect(path)) as conn:
        conn.row_factory = sqlite3.Row
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        tables = {
            str(row[0])
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type IN ('table', 'view')"
            ).fetchall()
        }
        expected_tables = {
            "campaigns",
            "sessions",
            "npcs",
            "locations",
            "items",
            "quests",
            "player_decisions",
            "party_members",
            "session_notes",
            "combatants",
            "campaign_turns",
            "solo_state",
            "encounters",
            "location_edges",
            "campaign_events",
        } | {
            "meta",
            "session_embeddings",
            "homebrew_entities",
            "homebrew_traits",
            "campaign_rule_overrides",
            "sessions_fts",
        }
        assert expected_tables <= tables, expected_tables - tables
        meta = {
            r["key"]: r["value"]
            for r in conn.execute("SELECT key, value FROM meta").fetchall()
        }
        assert meta["schema_version"] == "1"
        assert meta["exported_from"] == "GOLDEN CAMPAIGN"
        assert meta["source_campaign_id"] == str(seeded["campaign"].id)
        datetime.fromisoformat(meta["exported_at"])
        assert conn.execute("SELECT id FROM campaigns").fetchone()[0] == 1
        for table, count in GOLDEN_DB_COUNTS.items():
            # No WHERE clause: the standalone file is built fresh and
            # every copied row is remapped to campaign_id 1, so a bare
            # count is the whole table. (The homebrew tables are empty
            # by construction — the export copies CAMPAIGN_TABLES only —
            # and may not even carry campaign_id.)
            got = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            assert got == count, table


@pytest.mark.asyncio
async def test_export_routes_auth_and_missing(authenticated_client, client) -> None:
    """OD-m12: export routes enforce auth and 404 on unknown campaigns.
    Keyless /export and /export-db are 401 (missing key; a wrong key is
    403 — see app/api/security.py). /export-db on a missing campaign is
    404 like /export (PortabilityError -> 404); /export and /backup 404s
    are already covered by test_export_and_backup_missing_campaign_404.
    The corrupt-live-DB half of OD-m12 is deliberately NOT pinned here:
    a corrupt live DB raises sqlite3.DatabaseError out of the handler
    (500), and pinning 500 as a contract would bless the wrong behaviour
    — that needs a handler decision first, not a test."""
    from app.api.deps import get_repo

    get_repo.cache_clear()
    repo = get_repo()
    assert not repo.campaign_exists(424242)

    keyless_export = client.get("/campaign/export?campaign_id=1")
    assert keyless_export.status_code == 401, keyless_export.text
    keyless_db = client.get("/campaign/export-db?campaign_id=1")
    assert keyless_db.status_code == 401, keyless_db.text

    missing_db = authenticated_client.get("/campaign/export-db?campaign_id=424242")
    assert missing_db.status_code == 404, missing_db.text
    assert missing_db.json()["detail"] == "no campaign 424242"


def test_export_campaign_db_mid_export_failure_cleans_temp_file(
    tmp_path: Path, monkeypatch
) -> None:
    """OD-m13: a failure mid-export leaves no temp file behind. The
    export builds the standalone DB in a NamedTemporaryFile and deletes
    it on exception (portability.export_campaign_db); this test forces
    the failure on the third row insert and asserts the recorded temp
    path is gone. The HTTP /export and /export-db responses are
    in-memory bytes, so the user-visible atomicity risk is low — the
    gap is the untested temp-file cleanup, hence a cleanup assertion
    rather than a partial-payload one."""
    from app.db import portability

    repo = CampaignRepository(str(tmp_path / "campaign.db"))
    seeded = _seed_campaign(repo, "TEMP CLEANUP CAMPAIGN")

    created: list[str] = []
    real_ntf = tempfile.NamedTemporaryFile

    def recording_ntf(*args, **kwargs):
        handle = real_ntf(*args, **kwargs)
        created.append(handle.name)
        return handle

    monkeypatch.setattr(tempfile, "NamedTemporaryFile", recording_ntf)
    calls = {"n": 0}
    real_insert = portability._insert_row

    def flaky_insert(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] >= 3:
            raise RuntimeError("simulated mid-export failure")
        return real_insert(*args, **kwargs)

    monkeypatch.setattr(portability, "_insert_row", flaky_insert)
    created.clear()

    with pytest.raises(RuntimeError, match="simulated mid-export failure"):
        export_campaign_db(repo, seeded["campaign"].id)
    assert calls["n"] >= 3, "the failure never fired mid-export"
    assert created, "no temp file was created during the export"
    assert all(not Path(p).exists() for p in created), created


def test_export_campaign_db_under_wal_is_complete_and_current(
    tmp_path: Path,
) -> None:
    """Exports stay complete once the live DB runs in WAL mode (M1 + N7).

    The row below is written after the repo opened the live DB, so under
    WAL it sits in the -wal file until checkpoint; a raw byte copy of
    campaign.db would miss it. The export must carry it, and the exported
    file must pass integrity_check on its own.
    """
    repo = CampaignRepository(str(tmp_path / "campaign.db"))
    seeded = _seed_campaign(repo)
    repo.upsert_npc(
        seeded["campaign"].id, "SAMPLE WAL NPC", disposition="wary"
    )
    with closing(sqlite3.connect(repo.db_path)) as conn:
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"

    payload = export_campaign_db(repo, seeded["campaign"].id)
    path = tmp_path / "campaign_wal_export.db"
    path.write_bytes(payload)

    with closing(sqlite3.connect(path)) as conn:
        conn.row_factory = sqlite3.Row
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        names = {
            row["name"] for row in conn.execute("SELECT name FROM npcs")
        }
        assert "SAMPLE WAL NPC" in names
        assert "SAMPLE MERCHANT" in names


def test_campaign_db_import_rejects_missing_file(tmp_path: Path) -> None:
    repo = CampaignRepository(str(tmp_path / "campaign.db"))
    # A read-only open of a missing file must be a clean PortabilityError,
    # not a raw sqlite3.OperationalError (HTTP 500) or a silently created
    # empty file.
    with pytest.raises(PortabilityError):
        import_campaign_db(repo, str(tmp_path / "does-not-exist.db"))
