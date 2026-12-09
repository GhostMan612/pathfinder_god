# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

"""Scene patch-diff sync (REA pass-1 §5.4a/§5.4c): diff, apply, frames.

Synthetic data only. Covers the stdlib-only port of the immer
produceWithPatches shape (only changed keys cross the wire), the
scene.patch / encounter_stage frame choice, and the /stream forwarding
in app.api.ask.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.agents.encounter_stage import stage_patch_event, stage_update_event
from app.agents.scene_sync import ScenePatch, apply_patch, diff_scenes
from app.api.ask import StreamEvent, _stage_stream_event

BEFORE = {
    "grid": {"w": 12, "h": 10, "tile_m": 1.5, "scale": "5ft"},
    "tokens": [
        {"id": "hero-1", "name": "Hero", "kind": "hero", "x": 1, "y": 1},
        {"id": "orc-1", "name": "Orc", "kind": "monster", "x": 5, "y": 5},
    ],
    "fog": {"color": "#0a0d14", "density": 0.9, "polygons": []},
    "rulers": [],
}

ENCOUNTER = SimpleNamespace(id=7, kind="combat")


def _after(**overrides: object) -> dict:
    import copy

    scene = copy.deepcopy(BEFORE)
    scene.update(overrides)
    return scene


def test_identical_scenes_diff_empty():
    assert diff_scenes(BEFORE, BEFORE) == []
    assert diff_scenes(BEFORE, _after()) == []


def test_single_key_change_yields_one_patch():
    after = _after()
    after["fog"] = {"color": "#0a0d14", "density": 0.5, "polygons": []}
    patches = diff_scenes(BEFORE, after)
    assert patches == [
        ScenePatch(path=("fog", "density"), op="set", value=0.5)
    ]


def test_nested_dict_and_list_diffs():
    after = _after()
    after["tokens"][0]["x"] = 2
    after["tokens"].append(
        {"id": "npc-1", "name": "Innkeep", "kind": "npc", "x": 3, "y": 3}
    )
    after["rulers"] = [
        {"start": {"x": 1, "y": 1}, "end": {"x": 4, "y": 1}, "style": "FILLED"}
    ]
    patches = diff_scenes(BEFORE, after)
    assert ScenePatch(path=("tokens", 0, "x"), op="set", value=2) in patches
    assert ScenePatch(
        path=("tokens", 2),
        op="set",
        value={"id": "npc-1", "name": "Innkeep", "kind": "npc", "x": 3, "y": 3},
    ) in patches
    assert ScenePatch(
        path=("rulers", 0),
        op="set",
        value={
            "start": {"x": 1, "y": 1},
            "end": {"x": 4, "y": 1},
            "style": "FILLED",
        },
    ) in patches
    assert apply_patch(BEFORE, patches) == after


def test_key_removal_and_list_shrink():
    after = _after()
    del after["fog"]["density"]
    after["tokens"] = after["tokens"][:1]
    patches = diff_scenes(BEFORE, after)
    assert ScenePatch(path=("fog", "density"), op="delete") in patches
    assert ScenePatch(path=("tokens", 1), op="delete") in patches
    assert apply_patch(BEFORE, patches) == after


def test_apply_round_trips_diff():
    after = _after()
    after["grid"]["w"] = 14
    after["tokens"][1]["y"] = 6
    after["tokens"][1]["rotation"] = 90.0
    after["fog"]["polygons"] = [
        {"points": [[0, 0], [12, 0], [12, 10], [0, 10]], "holes": [[[2, 2], [4, 2], [4, 4]]]}
    ]
    assert apply_patch(BEFORE, diff_scenes(BEFORE, after)) == after


def test_unknown_path_patch_rejected():
    with pytest.raises(ValueError, match="unknown scene patch path"):
        # A set under a missing intermediate cannot create the parent.
        apply_patch(BEFORE, [ScenePatch(path=("nope", "x"), op="set", value=1)])
    with pytest.raises(ValueError, match="unknown scene patch path"):
        apply_patch(BEFORE, [ScenePatch(path=("tokens", 9, "x"), op="set", value=1)])
    with pytest.raises(ValueError, match="unknown scene patch path"):
        apply_patch(BEFORE, [ScenePatch(path=("fog", "density"), op="delete"),
                              ScenePatch(path=("fog", "density"), op="delete")])
    with pytest.raises(ValueError, match="unknown scene patch path"):
        apply_patch(BEFORE, [ScenePatch(path=("tokens", 5), op="delete")])


def test_apply_does_not_mutate_input():
    import copy

    before = copy.deepcopy(BEFORE)
    after = _after()
    after["grid"]["w"] = 20
    result = apply_patch(BEFORE, diff_scenes(BEFORE, after))
    assert BEFORE == before
    assert result["grid"]["w"] == 20


def test_deterministic_key_order():
    after = _after()
    after["grid"]["h"] = 11
    after["grid"]["w"] = 13
    after["fog"]["density"] = 0.1
    after["tokens"][0]["y"] = 9
    first = diff_scenes(BEFORE, after)
    second = diff_scenes(BEFORE, after)
    assert first == second
    assert [p.path for p in first] == [
        ("fog", "density"),
        ("grid", "h"),
        ("grid", "w"),
        ("tokens", 0, "y"),
    ]


def test_patch_wire_round_trip():
    patch = ScenePatch(path=("tokens", 0, "x"), op="set", value=2)
    assert ScenePatch.from_dict(patch.to_dict()) == patch
    deleted = ScenePatch(path=("fog", "density"), op="delete")
    assert ScenePatch.from_dict(deleted.to_dict()) == deleted
    assert "value" not in deleted.to_dict()
    with pytest.raises(ValueError):
        ScenePatch.from_dict({"path": ["tokens"], "op": "replace"})
    with pytest.raises(ValueError):
        ScenePatch.from_dict({"path": "tokens", "op": "set", "value": 1})


def test_stage_patch_event_none_when_identical():
    assert stage_patch_event(ENCOUNTER, BEFORE, _after()) is None


def test_stage_patch_event_frame_shape():
    after = _after()
    after["tokens"][0]["x"] = 2
    frame = stage_patch_event(ENCOUNTER, BEFORE, after)
    assert frame is not None
    assert frame["type"] == "scene.patch"
    assert frame["encounter_id"] == 7
    assert frame["kind"] == "combat"
    assert frame["patches"] == [
        {"path": ["tokens", 0, "x"], "op": "set", "value": 2}
    ]
    assert "scene" not in frame


def test_stage_update_event_prefers_small_patch():
    after = _after()
    after["tokens"][0]["x"] = 2
    frame = stage_update_event(ENCOUNTER, BEFORE, after)
    assert frame["type"] == "scene.patch"


def test_stage_update_event_falls_back_to_snapshot():
    after = _after()
    # No before-scene: first activation always sends the full snapshot.
    frame = stage_update_event(ENCOUNTER, None, after)
    assert frame["type"] == "encounter_stage"
    assert frame["scene"] == after
    # Identical scenes: nothing changed, still the snapshot.
    frame = stage_update_event(ENCOUNTER, BEFORE, _after())
    assert frame["type"] == "encounter_stage"
    # A diff as large as the scene itself is not worth patching.
    huge = _after()
    huge["tokens"] = [
        {"id": f"t-{i}", "name": "X" * 200, "kind": "monster", "x": i, "y": i}
        for i in range(50)
    ]
    frame = stage_update_event(ENCOUNTER, BEFORE, huge)
    assert frame["type"] == "encounter_stage"


def test_stage_stream_event_forwards_patch():
    after = _after()
    after["tokens"][0]["x"] = 2
    patch_frame = stage_patch_event(ENCOUNTER, BEFORE, after)
    assert patch_frame is not None
    event = _stage_stream_event(patch_frame)
    assert isinstance(event, StreamEvent)
    assert event.type == "scene.patch"
    assert event.encounter_id == 7
    assert event.patches == patch_frame["patches"]
    assert event.scene is None


def test_stage_stream_event_forwards_snapshot():
    event = _stage_stream_event(stage_update_event(ENCOUNTER, None, BEFORE))
    assert event.type == "encounter_stage"
    assert event.scene == BEFORE
    assert event.patches is None
