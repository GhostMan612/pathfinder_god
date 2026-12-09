# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

"""Scene patch-diff sync for the encounter stage.

Clean-room port of the *idea* in REA pass-1 §5.4c (``~/workspace/your_files/
pathfinder-god-rea-pass-1-2026-12-07.md``): the Owlbear SDK's
``SceneItemsApi.updateItems`` mutates a draft with immer's
``produceWithPatches`` and sends only the changed keys over the bus.
Pathfinder does the same shape with stdlib only — no immer, no new
dependency: ``diff_scenes`` walks two plain ``dict`` scenes and returns
``ScenePatch`` values (path + explicit ``set``/``delete`` op), and
``apply_patch`` replays them. The hub sends a ``scene.patch`` frame over
the ``/stream`` WebSocket when only part of a scene changed; full-scene
``encounter_stage`` snapshots keep their existing type and behavior.

Attribution (REA pass-1 §5.4a/§5.4b/§5.4c): the MessageBus protocol
(origin check + ready handshake + nonce-suffixed request/response +
timeout) and the API taxonomy below are adapted from the Owlbear Rodeo
SDK (MIT, Copyright (c) Owlbear Rodeo) — protocol and vocabulary only,
implemented natively in Python/JS. No SDK code was pasted, no legacy 1.0
code (no LICENSE) and no GPL extension code was used. Sources:
``owlbear-sdk/src/messages/MessageBus.ts``,
``owlbear-sdk/src/api/scene/SceneItemsApi.ts`` (``updateItems`` /
``produceWithPatches``), ``owlbear-sdk/src/api/scene/SceneHistoryApi.ts``,
``owlbear-sdk/src/api/ToolApi.ts``,
``owlbear-sdk/src/api/BroadcastApi.ts``. The MIT license text follows:

    MIT License

    Copyright (c) Owlbear Rodeo

    Permission is hereby granted, free of charge, to any person obtaining a
    copy of this software and associated documentation files (the
    "Software"), to deal in the Software without restriction, including
    without limitation the rights to use, copy, modify, merge, publish,
    distribute, sublicense, and/or sell copies of the Software, and to
    permit persons to whom the Software is furnished to do so, subject to
    the following conditions:

    The above copyright notice and this permission notice shall be included
    in all copies or substantial portions of the Software.

    THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
    EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
    MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.
    IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY
    CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT,
    TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE
    SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any, Literal

# ── Owlbear SDK API taxonomy → Pathfinder coverage (REA pass-1 §5.4b) ──
# The SDK splits its surface into one API per concern
# (owlbear-sdk/src/api/ + src/api/scene/). This is the checklist for
# Pathfinder's own plugin surface — which router/module covers each SDK
# surface today, and where the gap is. No router was refactored for this;
# the mapping is documentation, kept next to the sync code it describes.
#
#   SceneItemsApi (get/update/add/delete items, onChange)
#       → hub/app/api/maps.py (POST /map/generate, SceneResponse) +
#         hub/app/agents/encounter_stage.py (encounter_stage WS frame) +
#         hub/app/agents/map_maker.py (MapScene / MapToken / MapProp).
#         Patch-diff updates land here (this module).
#   SceneFogApi (get/set color, strokeWidth, filled, onChange)
#       → hub/app/agents/fog_of_war.py (FogMask settings surface) +
#         hub/app/api/maps.py (POST /fog/reveal). Fog *geometry* is not
#         in the SDK at all; Pathfinder's polygon-mask fog (§5.3) is the
#         clean-room technique, not an SDK port.
#   SceneGridApi (grid get/set, onChange)
#       → hub/app/agents/map_maker.py (MapGrid: scale + measurement) +
#         hub/app/api/maps.py (GridResponse).
#   SceneHistoryApi (undo / redo / canUndo / canRedo)
#       → NOT PRESENT. Pathfinder has no undo/redo for scene edits; the
#         encounter state is append-only event-sourced history, not a
#         command stack. Recorded as a gap, not built here.
#   ToolApi (register tool/mode/action; down/move/up/drag/key lifecycle)
#       → NOT PRESENT. hub/app/static/stage.js has no tool-mode code
#         today (no pointer/keyboard tool handlers), so the §5.4d event
#         vocabulary (TOOL_DOWN / TOOL_MOVE / TOOL_UP / DRAG_START /
#         DRAG_END / KEY_DOWN / ACTIVATE / DEACTIVATE) is spec-only:
#         adopt the names when a stage tool system is built, do not
#         invent one for this PR.
#   BroadcastApi (channel send/subscribe, REMOTE/LOCAL/ALL)
#       → hub/app/api/ask.py (/stream WebSocket) — the hub already
#         broadcasts turn/stage frames to every connected client; there
#         is no channel namespacing yet.
#   RoomApi / PartyApi / PlayerApi (room, party, player state)
#       → hub/app/agents/encounter_state.py + hub/app/agents/
#         combat_tracker.py (encounter/combat state) + hub/app/db/
#         repository.py (campaign/party rows). No separate room concept.
#   InteractionApi / ContextMenuApi / ModalApi / PopoverApi /
#   NotificationApi / ViewportApi / ThemeApi / AssetsApi / ActionApi
#       → NO Pathfinder equivalent yet. These are UI-chrome surfaces for
#         a plugin host; the stage page (hub/app/static/stage.js) is a
#         single static island with no plugin panel. The MessageBus in
#         hub/app/static/message_bus.js is the transport they would hang
#         off — the host is a follow-up, not this PR.
#   Builders (ImageBuilder / WallBuilder / LightBuilder / RulerBuilder /
#   ShapeBuilder / TextBuilder / PathBuilder / PointerBuilder / ...)
#       → DELIBERATELY NOT ADDED. MapToken / MapProp / MapLight /
#         MapRuler are plain dataclasses with defaults + loud validation
#         in __post_init__ (hub/app/agents/map_maker.py); a builder layer
#         on top would be ceremony with no call site. If a builder fits
#         later, it belongs in map_maker.py next to the dataclasses.

Path = tuple[str | int, ...]
PatchOp = Literal["set", "delete"]


@dataclass(frozen=True)
class ScenePatch:
    """One changed key in a scene: a path, an op, and (for ``set``) a value.

    ``path`` is a tuple of dict keys / list indices from the scene root,
    e.g. ``("tokens", 0, "x")`` or ``("fog", "polygons")``. ``op`` is
    ``"set"`` (write ``value`` at ``path``, creating a missing dict key
    or appending at a list index equal to the list length) or ``"delete"``
    (remove the key / list element at ``path``).
    """

    path: Path
    op: PatchOp
    value: Any = None

    def to_dict(self) -> dict[str, Any]:
        """Wire form: JSON-safe, ``{"path": [...], "op": ..., ...}``."""
        out: dict[str, Any] = {"path": list(self.path), "op": self.op}
        if self.op == "set":
            out["value"] = copy.deepcopy(self.value)
        return out

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> ScenePatch:
        """Parse a wire patch; raises ``ValueError`` loudly on bad input."""
        if not isinstance(raw, dict):
            raise ValueError(f"scene patch must be an object, got {raw!r}")  # noqa: TRY004
        path = raw.get("path")
        if not isinstance(path, list) or not all(
            isinstance(p, (str, int)) for p in path
        ):
            raise ValueError(f"scene patch path must be a list of keys, got {path!r}")
        op = raw.get("op")
        if op not in ("set", "delete"):
            raise ValueError(f"scene patch op must be 'set' or 'delete', got {op!r}")
        return cls(
            path=tuple(path),
            op=op,  # type: ignore[arg-type]
            value=copy.deepcopy(raw.get("value")),
        )


def _diff_into(before: Any, after: Any, path: Path, out: list[ScenePatch]) -> None:
    """Append the patches that turn ``before`` into ``after`` at ``path``."""
    if type(before) is not type(after) and not (
        isinstance(before, (int, float))
        and isinstance(after, (int, float))
        and not isinstance(before, bool)
        and not isinstance(after, bool)
    ):
        # Different shapes (dict vs list, scalar vs collection, ...) —
        # one whole-value set; do not recurse across the type boundary.
        if before != after:
            out.append(ScenePatch(path=path, op="set", value=copy.deepcopy(after)))
        return
    if isinstance(before, dict) and isinstance(after, dict):
        for key in sorted(set(before) | set(after), key=str):
            if key not in before:
                out.append(
                    ScenePatch(
                        path=path + (key,), op="set", value=copy.deepcopy(after[key])
                    )
                )
            elif key not in after:
                out.append(ScenePatch(path=path + (key,), op="delete"))
            else:
                _diff_into(before[key], after[key], path + (key,), out)
        return
    if isinstance(before, list) and isinstance(after, list):
        for index in range(min(len(before), len(after))):
            _diff_into(before[index], after[index], path + (index,), out)
        for index in range(len(before), len(after)):
            out.append(
                ScenePatch(
                    path=path + (index,),
                    op="set",
                    value=copy.deepcopy(after[index]),
                )
            )
        # Removals go out highest-index-first so a client applying the
        # patches in order never shifts a not-yet-deleted element.
        for index in range(len(before) - 1, len(after) - 1, -1):
            out.append(ScenePatch(path=path + (index,), op="delete"))
        return
    if before != after:
        out.append(ScenePatch(path=path, op="set", value=copy.deepcopy(after)))


def diff_scenes(before: dict[str, Any], after: dict[str, Any]) -> list[ScenePatch]:
    """Return the patches that turn scene ``before`` into scene ``after``.

    Pure function, stdlib only. Dict keys are visited in sorted order, so
    the same input always yields the same patch list. Identical scenes
    yield ``[]``; a whole-value change at a key yields one ``set`` patch
    at that key rather than a spray of leaf patches.
    """
    if not isinstance(before, dict) or not isinstance(after, dict):
        raise ValueError("diff_scenes expects two scene dicts")  # noqa: TRY004
    patches: list[ScenePatch] = []
    _diff_into(before, after, (), patches)
    return patches


def _navigate(scene: Any, path: Path) -> Any:
    """Return the container at ``path``; raises ``ValueError`` if missing."""
    current = scene
    for step in path:
        if isinstance(current, dict):
            if step not in current:
                raise ValueError(f"unknown scene patch path: {list(path)!r}")
            current = current[step]
        elif isinstance(current, list):
            if not isinstance(step, int) or step < 0 or step >= len(current):
                raise ValueError(f"unknown scene patch path: {list(path)!r}")
            current = current[step]
        else:
            raise ValueError(f"unknown scene patch path: {list(path)!r}")  # noqa: TRY004
    return current


def apply_patch(scene: dict[str, Any], patches: list[ScenePatch]) -> dict[str, Any]:
    """Return a new scene with ``patches`` applied; the input is untouched.

    Raises ``ValueError`` loudly on any unknown path: a ``set`` whose
    parent path does not exist, a ``set`` at a list index past the end
    (index == length is an append and is allowed), or a ``delete`` of a
    key / index that is not there. Patches apply in list order, so a
    ``diff_scenes`` list with highest-index-first list removals replays
    exactly.
    """
    if not isinstance(scene, dict):
        raise ValueError("apply_patch expects a scene dict")  # noqa: TRY004
    result = copy.deepcopy(scene)
    for patch in patches:
        if not patch.path:
            if patch.op == "set":
                if not isinstance(patch.value, dict):
                    raise ValueError("root scene patch must set a dict value")
                result = copy.deepcopy(patch.value)
                continue
            raise ValueError("cannot delete the scene root")
        parent = _navigate(result, patch.path[:-1])
        last = patch.path[-1]
        if isinstance(parent, dict):
            if patch.op == "set":
                if not isinstance(last, str):
                    raise ValueError(
                        f"dict patch key must be a string, got {last!r}"
                    )
                parent[last] = copy.deepcopy(patch.value)
            else:
                if last not in parent:
                    raise ValueError(
                        f"unknown scene patch path: {list(patch.path)!r}"
                    )
                del parent[last]
        elif isinstance(parent, list):
            if not isinstance(last, int):
                raise ValueError(  # noqa: TRY004
                    f"list patch index must be an int, got {last!r}"
                )
            if patch.op == "set":
                if last < 0 or last > len(parent):
                    raise ValueError(
                        f"unknown scene patch path: {list(patch.path)!r}"
                    )
                if last == len(parent):
                    parent.append(copy.deepcopy(patch.value))
                else:
                    parent[last] = copy.deepcopy(patch.value)
            else:
                if last < 0 or last >= len(parent):
                    raise ValueError(
                        f"unknown scene patch path: {list(patch.path)!r}"
                    )
                del parent[last]
        else:
            raise ValueError(f"unknown scene patch path: {list(patch.path)!r}")  # noqa: TRY004
    return result
