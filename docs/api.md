# Hub API reference

Source of truth: [`../shared/openapi.yaml`](../shared/openapi.yaml) (v0.1.0).
Interactive playground (hub running): `http://localhost:8000/docs`.

## REST

| Method | Path | Body / Query | Returns |
|---|---|---|---|
| GET | `/health` | — | `{status, version, ollama_model, databases_found[]}` |
| GET | `/ready`, `/health/detailed`, `/version`, `/metrics`, `/metrics/json` | — | Readiness probe (db + ollama checks), detailed health, version, Prometheus text / JSON metrics |
| POST | `/ask` | `{query, edition=both, mode?, history=[[role,text]…]}` | `{answer, backend, mode, edition, sources[]}` |
| POST | `/generate/{kind}` | `{prompt, edition}` · kind ∈ `npc monster boss map campaign encounter` | Same as `/ask` (mode forced) |
| POST | `/generate/character` | `{prompt}` | `{valid, character?, errors[]}` — LLM + Rules Lawyer validated |
| POST | `/generate/loot` | `{prompt}` | `{valid, item?, craft_dc?, errors[]}` — rune/price/dice validated |
| POST | `/combat/resolve-strike` | `{attack_roll, target_ac, damage_roll, target_hp, target_temp_hp?}` | `{outcome, damage_dealt, new_hp, new_temp_hp, notes}` |
| POST | `/combat/end-turn` | `{conditions[], current_hp?}` | `{conditions[], notes, damage_taken}` — persistent damage + flat checks |
| POST | `/encounter/generate` | `{party_level, party_size, threat, theme}` | `{target_xp, total_xp, monsters[]}` — XP-budget exact |
| POST | `/map/generate` | `{prompt, grid_enabled=true, campaign_id?}` | `{valid, gm_base64_png, player_base64_png, width, height, rooms[], secret_features[], scene, encounter_id?}` — active-battle maps carry linked tokens |
| GET | `/rules/search` | `?q=&edition=both&limit=5` | `{query, edition, results: RuleHit[]}` — exact-name first |
| GET | `/campaign?campaign_id=` | — | `{party[], notes[]}` |
| POST | `/campaign/note` | `{prompt, response}` | Updated state (+ background continuity) |
| POST | `/campaign/reset` | — | Fresh state |
| GET | `/campaign/export?campaign_id=` | — | Full dump (campaigns, sessions, npcs, locations, items, quests, decisions, party) |
| GET | `/campaign/list` | — | List campaign summaries (`[{id, name, edition, summary, created_at, updated_at}]`) |
| POST | `/campaign/import` | Export payload | Merged state (incl. sessions, notes, decisions) |
| POST | `/campaign/summarize-session` | `{events[], campaign_name}` | `{summary, event_count}` — chronicler journal entry |
| GET/POST | `/campaign/npcs`, `/campaign/party` | NPC/member JSON | IDs + names |
| GET | `/campaign/{campaign_id}/party` | — | Scoped party members (ordered by name) |
| POST | `/campaign/{campaign_id}/party/sync`, `/campaign/party/sync` | `PartySyncRequest` (`uuid`, `name`, `expected_revision?`, `idempotency_key?`, `player_name?`, stats; omits/null `player_name` preserves existing value on update) | `{id, uuid, name, revision, updated_at, status}` (`404` `campaign_not_found` if campaign missing; `409` with `error: "conflict"` on revision/UUID mismatch or stale retry after later revision; `error: "idempotency_conflict"` on idempotency key payload/UUID mismatch) |
| GET | `/campaign/backup` | - | Full export as download |
| POST | `/campaign/create` | `{name, edition=2e, premise?, hero_prompt?}` | `{campaign_id, opening_narration, ...}` |
| POST | `/campaign/{campaign_id}/turn` | `{action, actor=player, seed?}` | `TurnResponse` (dice, HP, conditions, narration, choices, encounter) |
| GET | `/campaign/{campaign_id}/state` | - | Solo state (phase, round, world tick, active encounter, combatants, quests, recent turns, chronicle) |
| GET | `/campaign/{campaign_id}/graph` | - | `{campaign_id, world_tick, current_location_id, nodes[], edges[], event_count}` |
| POST | `/campaign/{campaign_id}/graph/edges` | `{from_location_id, to_location_id, kind=trail, label?, travel_ticks=1, state?, bidirectional=false}` | One travel edge (plus the reverse when bidirectional) |
| POST | `/campaign/{campaign_id}/move` | `{location_id, summary?}` | `{location, tick, edge, event}`; advances the world clock |
| GET | `/campaign/{campaign_id}/events` | `?limit=&since_tick=&location_id=&encounter_id=&kind=` | Breadcrumb trail, oldest event first |
| GET | `/campaign/{campaign_id}/encounters` | - | `{campaign_id, encounters[]}` newest first |
| GET | `/campaign/{campaign_id}/encounters/{encounter_id}` | - | One encounter lifecycle record |
| POST | `/campaign/{campaign_id}/encounters` | `{kind, status=pending, summary?, state?, seed?, location_id?}` | Create any encounter kind |
| POST | `/campaign/{campaign_id}/encounters/{encounter_id}/transition` | `{status, summary?, state?}` | One validated lifecycle transition |
| POST | `/campaign/{campaign_id}/combat/start` | `{monster_names?, theme?, threat, party_level, seed?}` | Combat state + `encounter_id` |
| POST | `/campaign/{campaign_id}/combat/end-turn`, `/combat/end` | - | Combat state |
| POST | `/rules/fetch` | `{q, edition}` | Scrape one missing term into the DB permanently (1e live; else 404 + queued) |
| POST | `/rules/missed` | `{queries: [{q, edition}]}` | Queue offline misses for backfill |
| GET | `/rules/missed?limit=` | — | Queued misses (backfill feed) |

`RuleHit = {name, content, system, category, source_book}`.
`backend` is `ollama` or `raw-excerpts` (LLM down — excerpts still answer).
`edition` accepts `1e 2e both` (aliases like `pf2e` normalized server-side).

### Breadcrumb graph and world clock

Locations are graph nodes and `location_edges` are directed travel links
(`road`, `trail`, `door`, `stairs`, `portal`, `other`). Every campaign starts
with no edges. On the first traversal between two known locations the hub
records a discovered `trail` edge (and its reverse), so the party's route
accumulates as the campaign does; explicit roads can be created up front with
`POST /graph/edges`.

`GET /graph` returns the nodes, edges, current location, `world_tick`, and the
number of events. `POST /move` requires a known `location_id`, advances the
clock by the traversed edge's `travel_ticks` (at least 1), moves
`solo_state.current_location_id`, and appends a `move` event.

`campaign_events` is the campaign memory: immutable rows stamped with `tick`
and optionally `location_id` and `encounter_id`. `GET /events` returns the most
recent `limit` events oldest-first, so a client can replay the trail in order.
`tick = 0` is campaign creation; travel advances it, while encounters and turns
are stamped at the current tick.

### Encounter lifecycle

An encounter is campaign-scoped state: `kind` ∈ `battle loot door trap npc`,
`status` ∈ `pending active resolved failed abandoned`. Only one encounter per
campaign may be `active` (database-enforced). Legal transitions:

```
pending -> active | abandoned
active  -> resolved | failed | abandoned
resolved | failed | abandoned -> terminal
```

Every encounter carries a `location_id`, inferred from the party's current
location when the caller omits it. `POST /campaign/{id}/encounters` creates any
kind (the door/trap/NPC/loot lifecycle entry point), and
`POST /campaign/{id}/encounters/{encounter_id}/transition` applies one validated
transition. Both append `encounter_created` / `encounter_transition` events to
the breadcrumb trail in the same transaction.

`instant: true` is the trap carve-out. A pending trap may transition directly
to `resolved` (avoided or disarmed) or `failed` (triggered) without becoming
`active`, so a one-roll hazard never waits behind a battle or door encounter.
That transition is logged as a `hazard_resolved` event with `instant: true`.
The carve-out is trap-only; other kinds still follow the normal matrix.

`POST /combat/start` creates a `battle` encounter in `pending`, activates it
once the roster is built, and returns its `encounter_id`. `POST /combat/end`
resolves it; wiping out the last active monster resolves it as `resolved`, while
losing the last hero resolves it as `failed`. A new battle abandons the previous
active encounter. `GET /state` includes the current `active_encounter`.

#### GM encounter tools

The GM tool loop exposes `trigger_door`, `trigger_npc`, `trigger_loot`, and
`transition_encounter`. They call the same `CampaignRepository` methods as the
generic REST routes — there are no per-kind REST routes and the hub never calls
itself over HTTP. A trigger creates the encounter at the party's current
location and activates it when the active slot is free; if another encounter
is already active, it stays `pending` and the tool returns a note. The
transition tool applies the validated matrix, including `instant: true` for a
pending trap.

#### Automatic turn-action detection

Plain solo turns do not need a GM tool call to trigger an encounter. Before the
normal deterministic resolver runs, `SoloLoop` detects door, NPC, loot, and trap
actions from the raw text (`I open the door`, `I talk to the merchant`,
`I search the chest`, `I disarm the trap`) and creates/advances the encounter
through the same `CampaignRepository` methods as the routes and tools. This is
the path behind the Spoke's `type: "turn"` frame.

- A matched action creates the encounter at the party's current location and
  tries to activate it. If another encounter already holds the active slot, it
  stays `pending` with the reason in the turn notes.
- A one-roll trap attempt (`disarm`, `trigger`, `step on`, `avoid`) rolls the
  seeded skill check into the turn's normal `dice_rolls` and resolves through
  `instant: true`; it never takes the active slot. A multi-turn disarm
  (`begin`/`start`/`continue`/`work on`/`carefully`/`slowly`) activates the trap
  instead.
- The normal resolution still runs. `I search the chest` creates the loot
  encounter and still rolls the search skill check.
- `TurnResult` and the REST `TurnResponse` carry `encounter: { ... } | null`.
  The WS turn stream emits an `encounter` frame with the same record plus
  `activated`, `instant`, and `note`.

### Encounter map links

When `/map/generate` is called with `campaign_id` and that campaign has an
active `battle`, the generator links hero/monster/npc tokens to the active
combatants by `(kind, name)` and FIFO order. Each linked token carries
`encounter_id` and `combatant_id` alongside its grid cell `x`/`y`/`z`; the
response also exposes the top-level `encounter_id`. Unmatched map dressing
(loot, extra NPCs) keeps `combatant_id = null`.

The linked scene is persisted on the encounter's `state.map` so reopening the
encounter does not regenerate it:

```
state.map = {
  encounter_id,
  grid: {w, h, tile_m},
  scene: Scene,                 # full scene, tokens include the IDs
  linked_token_count,
  linked_tokens: [Token]        # only tokens with a combatant_id
}
```

The GM `generate_map` tool performs the same linking and persistence when used
during an active battle. Other encounter kinds do not claim map tokens yet.

## WebSocket `/stream` (alias of `/ask/stream`)

Send one JSON frame: `{query, edition, mode?, history}`. Receive frames:

```
{type: "start", backend, model} → {type: "chunk", text}* →
{type: "end", sources[]} | {type: "error", message}
```

The answer runs inside `PFGOD_LLM_TURN_BUDGET_S` (default 30 s). Past it the
hub sends `{type: "error", code: "timeout", message}` and stops.

Every websocket on the hub (this one, `/voice/asr-stream`, the face socket)
is capped per socket address: `PFGOD_WS_MAX_PER_IP` open at once (default 4)
and `PFGOD_WS_CONNECTS_PER_MIN` new connections a minute (default 30). Over
either limit the socket is closed with code 1013 before it is accepted. No
header changes the bucket.

The Spoke emits its own `retrying` frame across reconnects (server regenerates
the answer; clients should clear partial text). 15s ping keeps Android Doze away.

### Solo turn frames (same `/stream` socket)

A solo campaign turn uses the same WebSocket instead of a separate
`/campaign/ws/{id}` route. Send a turn frame:

```json
{"type": "turn", "campaign_id": 1, "action": "I search the altar", "actor": "player", "seed": 123}
```

`type: "turn"` is accepted as a marker, but `campaign_id` + `action` are the
required fields. `actor` defaults to `"player"`; `seed` is optional and makes
resolution reproducible. Bounds match the REST turn: `campaign_id` 1 to
2147483647, `actor` 1 to 60 characters. A frame outside them gets
`{type: "error", code: "invalid_request", message}` and no turn is stored.
`supports_processors` defaults to `false`; an old
client sends no flag and is never paused. An opted-in client sends
`"supports_processors": true` and may then answer one structured pause with a
second frame (see below).

Event order and shapes:

```
{type: "start", campaign_id, turn_num, phase, round}
{type: "dice", dice_rolls[]}
{type: "hp", hp_changes[]}
{type: "encounter", encounter, activated, instant, note}  # when detected
{type: "conditions", conditions[]}
{type: "status", stage: "narrating"}  # before the LLM narration phase
{type: "narration", text, backend}* # sentence chunks; backend "ollama" | "offline"
{type: "end", result: TurnResult}   # result.encounter mirrors the frame
| {type: "error", message}
```

The `status` frame is additive and is emitted on opted-in and non-opted-in
turns alike; clients that do not recognise it ignore it. It marks the start of
the LLM phase so a slow local model is not mistaken for a dead Hub. That phase
is bounded by `PFGOD_LLM_TURN_BUDGET_S` (default 30s): a stalled or failing
local model falls back to deterministic narration and the turn still ends with
`end`; no new frame type is introduced for the fallback. Each `narration`
frame, and `result.backend` (also on the REST turn response), says whether the
model narrated (`"ollama"`) or the hub used its built-in text (`"offline"`), so
a client can show that the GM is offline. When Ollama is down the hub never
shows or stores its own prompt or a rules-search fallback as narration.

The resolver, RNG, and persisted state are identical to
`POST /campaign/{campaign_id}/turn`. A non-opted-in connection remains an
observer sink: a dropped client does not abort or partially apply the turn. An
opted-in turn can instead be held open waiting for a structured resume; the
hub bounds that wait at 290 seconds and then resolves deterministically without
a choice. When an API key is configured, turn frames and every resume frame
require `X-API-Key`, `Authorization: Bearer ...`, or `?api_key=...`. Ask frames
remain backward-compatible with keyless local installs.

### Typed pause / resume (opt-in only)

When `supports_processors: true` is sent and the action declares a recognized
processor, the hub emits a pause before deterministic resolution:

```json
{"type": "processor_state", "schema_version": 1,
 "resume_token": "<opaque>", "resume_kind": "skill_check",
 "payload": {"prompt": "Choose a skill and DC.",
             "options": [{"skill": "Stealth", "dc": 12}]}}
```

`resume_kind` is one of `skill_check`, `spell_slot`, `inventory_pick`. Option
shapes are `skill` + `dc`, `slot_rank` + `slot_index`, and `item_id` + `name`
respectively. All options come from hub state; the model never invents the
schema or parses a free-text answer. Answer on the same socket:

```json
{"type": "resume", "schema_version": 1, "resume_token": "<opaque>",
 "resume_kind": "skill_check", "payload": {"skill": "Stealth", "dc": 12}}
```

The hub re-checks the API key, validates the payload against the declared
kind, and consumes the token. Tokens are single-use, bound to campaign id,
turn number and kind, and expire after 300 seconds. Invalid, replayed, expired,
wrong-campaign or wrong-kind tokens yield:

```json
{"type": "resume_error", "code": "invalid_resume", "message": "Invalid resume token."}
```

That branch emits no `end`; the client clears the modal, shows the message and
closes the socket. A wait that times out emits `code: "timeout"` and then the
normal `end` frame carrying the deterministic no-choice result; the client must
keep the socket open until that `end` arrives. The 290-second wait is shorter
than the 300-second token TTL so the wait always fires first.

`shared/openapi.yaml` documents the REST contract only; this section is the
authoritative WebSocket contract.

## mDNS discovery (out-of-band, no auth)

Service `_pathfindergod._tcp.local`, port 8000, TXT `version / model / app`.
Browse → resolve A record → `GET /health` to verify → connect. Fallbacks:
hotspot gateway `192.168.137.1:8000`, emulator `10.0.2.2:8000`, last-known URL.
