# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================
"""Attach the current location's deterministic map scene to an encounter.

The map generator already persists its scene under ``state.map.scene``.  The
3D stage uses the same scene object under ``state.scene`` so a client can switch
without a second fetch.  When no map exists yet, this module derives one with
the same deterministic ``MapMakerAgent.derive_scene`` the GM tool uses; no LLM
call and no second map path.
"""

from __future__ import annotations

import copy
import json
import logging
from typing import Any

from app.agents.map_maker import MapLayout, MapMakerAgent, MapRoom
from app.agents.scene_sync import diff_scenes

logger = logging.getLogger(__name__)


def scene_from_state(state: dict | None) -> dict | None:
    """Return the scene stored on an encounter state, if any."""
    if not isinstance(state, dict):
        return None
    existing = state.get("scene")
    if isinstance(existing, dict):
        return copy.deepcopy(existing)
    map_scene = (state.get("map") or {}).get("scene")
    if isinstance(map_scene, dict):
        return copy.deepcopy(map_scene)
    return None


def stage_scene_for_location(
    repo: Any, campaign_id: int, location_id: int | None
) -> dict | None:
    """Return an existing scene at this location, or a deterministic fallback."""
    if location_id is None:
        return None

    # The active encounter owns the stage: its scene wins even when a newer
    # resolved encounter at the same location already has one. This is a
    # direct query, so it also survives campaigns with more than 200
    # encounters (list_encounters caps at 200).
    active = repo.get_active_encounter(campaign_id)
    if active is not None and active.location_id == location_id:
        scene = scene_from_state(active.state)
        if scene is not None:
            return scene

    for encounter in repo.list_encounters(campaign_id, limit=200):
        if encounter.location_id != location_id:
            continue
        scene = scene_from_state(encounter.state)
        if scene is not None:
            return scene

    location = repo.get_location(campaign_id, location_id)
    name = location.name if location is not None else "Unknown Location"
    width, height = 12, 10
    layout = MapLayout(
        width=width,
        height=height,
        rooms=[MapRoom(x=1, y=1, w=width - 2, h=height - 2, name=name)],
        secret_features=[],
    )
    heroes, monsters, npcs, loot = MapMakerAgent.entities_from_campaign(
        repo, campaign_id
    )
    scene = MapMakerAgent.derive_scene(
        layout,
        heroes=heroes,
        monsters=monsters,
        npcs=npcs,
        loot=loot,
    )
    return scene.to_dict()


def attach_stage_scene(
    repo: Any,
    campaign_id: int,
    encounter: Any,
) -> dict | None:
    """Persist the location scene on an encounter without changing status."""
    existing = (encounter.state or {}).get("scene")
    if isinstance(existing, dict):
        return copy.deepcopy(existing)

    scene = stage_scene_for_location(
        repo, campaign_id, getattr(encounter, "location_id", None)
    )
    if scene is None:
        return None
    try:
        updated = repo.attach_encounter_map(
            campaign_id,
            encounter.id,
            {
                "encounter_id": encounter.id,
                "grid": scene.get("grid"),
                "scene": scene,
                "linked_token_count": 0,
                "linked_tokens": [],
                "source": "encounter_stage",
            },
        )
        stored = (updated.state or {}).get("scene")
        if isinstance(stored, dict):
            return copy.deepcopy(stored)
    except (TypeError, ValueError):
        logger.exception(
            "could not attach stage scene to encounter %s", encounter.id
        )
    return scene


def stage_event(encounter: Any, scene: dict) -> dict:
    """Build the WS frame that tells a client to switch to the 3D stage."""
    return {
        "type": "encounter_stage",
        "encounter_id": encounter.id,
        "kind": encounter.kind,
        "scene": scene,
    }


def stage_patch_event(
    encounter: Any, before: dict, after: dict
) -> dict | None:
    """Build a ``scene.patch`` frame for the diff from ``before`` to ``after``.

    Returns ``None`` when the scenes are identical (nothing to send).
    The frame carries only the changed keys — the immer ``produceWithPatches``
    shape from REA pass-1 §5.4c, as ``ScenePatch`` wire dicts (see
    ``app.agents.scene_sync``). The client applies the patches to the scene
    it already holds; a client with no scene (or a different encounter)
    ignores the frame and fetches the full scene instead.
    """
    patches = diff_scenes(before, after)
    if not patches:
        return None
    return {
        "type": "scene.patch",
        "encounter_id": encounter.id,
        "kind": encounter.kind,
        "patches": [p.to_dict() for p in patches],
    }


def stage_update_event(
    encounter: Any, before: dict | None, after: dict
) -> dict:
    """Build the stage frame for a scene that may only partly have changed.

    When ``before`` is a scene the client plausibly already holds and the
    diff is non-empty and smaller than re-sending the whole scene, the
    frame is a ``scene.patch``; otherwise it is the full ``encounter_stage``
    snapshot — first activation, no previous scene, an empty diff, or a
    diff as large as the scene itself all fall back to the snapshot, so
    today's behavior is preserved exactly on every path that has no
    before-scene to diff against.
    """
    if before is not None:
        patch = stage_patch_event(encounter, before, after)
        if patch is not None:
            patch_bytes = len(
                json.dumps(patch["patches"], ensure_ascii=False).encode("utf-8")
            )
            scene_bytes = len(
                json.dumps(after, ensure_ascii=False).encode("utf-8")
            )
            if patch_bytes < scene_bytes:
                return patch
    return stage_event(encounter, after)
