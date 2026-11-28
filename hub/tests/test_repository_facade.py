# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.

from pathlib import Path

from app.db.repository import CampaignRepository

METHOD_INVENTORY = {
    "__init__", "_active_connection", "_append_event_on_conn", "_combatant_from_row",
    "_conn", "_edge_from_row", "_encounter_from_row", "_ensure_campaign", "_init_db",
    "_insert_combatant", "_location_from_row", "_npc_from_row", "_require_location",
    "_resolve_sync_integrity_conflict", "_serialize_conflict_row", "_sync_request_digest",
    "_upsert_location_edge_on_conn", "_world_tick_on_conn", "abandon_active_encounter",
    "add_combatant", "add_decision", "add_session_note", "append_event",
    "attach_encounter_map", "campaign_exists", "clear_combatants",
    "clear_non_hero_combatants", "count_events", "create_campaign", "create_encounter",
    "deactivate_combatants", "ensure_solo_state", "get_active_campaign_id",
    "get_active_encounter", "get_active_quests", "get_campaign_snapshot",
    "get_campaign_state", "get_campaign_summary", "get_combat_json", "get_combatant",
    "get_combatant_by_name", "get_combatants", "get_encounter", "get_items",
    "get_latest_session", "get_latest_session_num", "get_location", "get_location_edges",
    "get_locations", "get_next_turn_num", "get_npc", "get_npc_by_id", "get_npcs",
    "get_or_create_campaign", "get_party", "get_quests", "get_recent_turns", "get_session",
    "get_session_notes", "get_solo_state", "insert_session_notes", "insert_sessions_batch",
    "list_campaigns", "list_encounters", "list_events", "mirror_combat_json",
    "move_to_location", "record_turn", "reserve_turn_num", "reset_campaign",
    "resolve_active_encounter", "save_session", "search_sessions", "search_sessions_hybrid",
    "search_sessions_lexical", "set_combat_json", "set_current_location",
    "set_quest_objective", "sync_party_member", "transaction", "transition_encounter",
    "update_campaign_summary", "update_combatant", "update_solo_state", "upsert_combatant",
    "upsert_entities_batch", "upsert_item", "upsert_location", "upsert_location_edge",
    "upsert_npc", "upsert_party_batch", "upsert_party_member", "upsert_quest",
}


def make_repo(tmp_path: Path) -> CampaignRepository:
    return CampaignRepository(str(tmp_path / "campaign.db"))


def test_facade_initializes_and_exposes_domain_repos(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    assert repo.campaigns is repo
    assert repo.world is repo
    assert repo.sessions is repo
    assert repo.combat is repo
    assert repo.graph is repo
    assert repo.get_or_create_campaign(1, "Facade Campaign").id == 1
    assert repo.campaign_exists(1)


def test_round_trip_across_all_five_domains(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    repo.get_or_create_campaign(1, "Facade Campaign")

    npc_id = repo.upsert_npc(1, "Synthetic NPC")
    location_a = repo.upsert_location(1, "Synthetic Crypt")
    location_b = repo.upsert_location(1, "Synthetic Vault")
    item_id = repo.upsert_item(1, "Synthetic Sword")
    quest_id = repo.upsert_quest(1, "Synthetic Quest")
    edge = repo.upsert_location_edge(1, location_a, location_b, kind="door")
    repo.save_session(1, 1, "Synthetic summary", [], "Synthetic log")
    repo.add_session_note(1, 1, "Synthetic prompt", "Synthetic response")
    event = repo.append_event(1, "synthetic_event", summary="Synthetic event")
    encounter = repo.create_encounter(1, "battle", summary="Synthetic encounter")
    combatant_id = repo.add_combatant(1, "Synthetic Goblin", hp=5, max_hp=5)

    assert npc_id > 0
    assert item_id > 0
    assert quest_id > 0
    assert edge.to_location_id == location_b
    assert event.summary == "Synthetic event"
    assert encounter.campaign_id == 1
    assert combatant_id > 0

    assert len(repo.world.get_npcs(1)) == 1
    assert len(repo.world.get_locations(1)) == 2
    assert len(repo.world.get_items(1)) == 1
    assert len(repo.world.get_quests(1)) == 1
    assert len(repo.graph.get_location_edges(1)) == 1
    assert repo.sessions.get_session(1, 1).summary == "Synthetic summary"
    assert len(repo.sessions.get_session_notes(1)) == 1
    assert len(repo.combat.get_combatants(1)) == 1
    assert len(repo.combat.list_encounters(1)) == 1


def test_no_public_method_was_lost(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    missing = sorted(name for name in METHOD_INVENTORY if not hasattr(repo, name))
    assert missing == []
