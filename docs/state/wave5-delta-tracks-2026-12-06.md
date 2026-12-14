# Wave 5 Delta Tracks — Pathfinder God (TS MCP v1.1 + QA v1.2)

**Verdict: DELTA TRACKS COMPLETE — not a full audit, no green light implied.** Against main `804b345`, 6 Dec 2026. **Closed:** TS MCP C1, C6, C7; QA C2. **New:** TS MCP N1 (toNodeHandler wrong package, MEDIUM-HIGH — build requirement, not a live defect); QA C10 (title overstates the patch). **Partial:** TS MCP C2 (adapter arrived, package wrong); QA C4 (24h back for flakes only). **Still wrong, carried forward:** TS MCP C3/C4/C5/C8/C9/C10–C13 + N2; QA C1 (unchanged), C5 (still dropped), C6, C7. **Still open in the hub:** MB1-M1 (no Origin/Host middleware — re-verified); stage.js:320 timeout (D5); TQ-D release smoke (D3). All findings deduplicated against audits #16 (Testing/QA), #20 (HTML/CSS/JS), #22 (MCP Tool Bridges). Nothing re-audited; nothing re-filed.

**Scope & method.** Two read-only tracks (DT1, DT2) in a pristine worktree at `~/workspace/pfg-wave5-delta-worktree` (detached HEAD `804b345`, removed after). No hub suite run (execution-risk hold). PR #58's branch never fetched/diffed/checked out; PR #71 untouched. Main is `804b345`; PRs #86/#87/#88/#81 are all STILL OPEN drafts — their heads (`e35a952`, `0d7f3f7`, `5e9fdfd`, `3ec41bb`) are branch heads, NOT main. Sources: TS MCP v1.1 delta record (notes lines 541–595; 4 content sites, 8-hunk / 36-line diff); QA v1.2 changelog (notes lines 267–405; ONE content site, 26-line diff).

---

## DT1 — TS MCP Servers v1.1 delta (4 sites)

### Site 1 — C1 FIXED (Pack 3 snippet) — VERIFIED as port spec; MB1-M1 still open

**Hub re-verification (grep, `hub/app/`):** zero `Origin`/`Host` header reads. Only header reads are `face.py:85` (`X-API-Key`), `face.py:88` (`Authorization`), `face.py:329` (`HX-Request`), `security.py:463` (`X-Forwarded-For`, in `get_client_ip`, not a gate). The only "Origin" mentions are the CORS comment (`main.py:80–103`) and the `Referrer-Policy` value (`security.py:279`). Middleware inventory `main.py:73–76, 116–125` (`SecurityHeadersMiddleware`, `RequestLoggingMiddleware`, `RateLimitMiddleware`, `MetricsMiddleware`, `CORSMiddleware`) — none reads Origin/Host; zero `TrustedHostMiddleware` hits repo-wide. `SecurityHeadersMiddleware` (`security.py:270–294`) only *sets* response headers. Bind still `0.0.0.0:8000` (`config.py:107–108`). **MB1-M1 still open — VERIFIED.**

Note: CORS *is* now pinned, not `*` — `main.py:106–113` allows only `http://localhost:8000`, `http://127.0.0.1:8000`, `http://10.0.2.2:8000` (+ a real non-wildcard bind host), `allow_credentials=False`. That is a CORS allow-list, not a request gate: simple POSTs still execute, as audit #22 states.

**Port assessment — v1.1 snippet shape (with the N1 correction) is now paste-safe as a FastAPI port spec:**
- **Ports:** exact hostname parse of `Origin` via `urlparse` (accept `http:` + `127.0.0.1`/`localhost` only); exact-set `Host` check against `{"127.0.0.1:8000", "localhost:8000"}` (plus the emulator/LAN origins the hub actually serves — `10.0.2.2:8000` / pinned LAN host, per `main.py:106–121`); localhost acceptance (v1.0 rejected it while listing it); Bearer/API-key auth already exists (`security.py:179–204`).
- **Does NOT port:** `toNodeHandler`, `createMcpHandler`, Node `http` server shape, env-var header name (`LOCAL_AUTH_HDR` is a TS/vault convention, not a hub one).
- **Residual (carried from notes):** `isLoopbackOrigin` is hostname-only — accepts any loopback port; the `Host` exact-set check is the port gate. Combined they are consistent; either alone is not a fix. Also unmentioned by the book: the SDK's own `localhostHostValidation` / `localhostOriginValidation` guards — a future TS server should consider those instead of hand-rolling.

### Site 2 — C6 FIXED (pin `@^2.4.0`, CVE-2026-111770, CVSS 7.7) — VERIFIED, closed-for-Pathfinder

Zero `@modelcontextprotocol` hits repo-wide (whole-worktree grep, excluding `.git`). No root `package.json`; the only `package.json` is `.opencode/package.json`, whose sole dependency is `@opencode/plugin 2.0.23` (the lockfile's one "mcp" grep hit is an integrity-hash false positive, not a package). The 8 `.ts` files are all OpenCode plugins/tools (`.opencode/lib/`, `.opencode/plugins/`, `.opencode/tools/`), not MCP servers. **No TS MCP server and no `@modelcontextprotocol` dependency exists — C6 is closed-for-Pathfinder with that reason, not because the CVE was patched here.**

**Residual (carry-forward for any future TS server):** the October advisory siblings are still unmentioned in the book — CVE-2026-111768 (memory exhaustion), CVE-2026-111771 (bearer auth accepted tokens for another service), GHSA-f897-62hf-6gxq (body-size/batch length) — all covered by the ≥2.3.0 floor, but never named. The "2.4.0 is still latest" claim is notes-carried (verified live 6 Dec by the ingest); not re-checked in this track.

### Site 3 — C7 FIXED (bridge header env-overridable, default `X-Vault-API-Key`) — VERIFIED, irrelevant-to-hub (not contradictory)

Hub auth header is `X-API-Key`, hardcoded as a constant: `security.py:33` `API_KEY_HEADER_NAME = "X-API-Key"`, wired via `APIKeyHeader` (`security.py:180`) and `verify_api_key` with SHA-256 compare (`security.py:41–48, 190–204`); `Authorization: Bearer` accepted as an alternative (`security.py:63–64, 179, 184–185`). 26 `X-API-Key` hits across `hub/app/api/security.py`, `face.py`, `voice.py`, `stage.js`, `hub/tests/*`, `tools/command_center/hub_api.py`. Zero `X-Vault-API-Key` hits anywhere in the worktree.

**Verdict: irrelevant, not contradictory.** The v1.1 default is a *vault* (cross-repo, 8790) header; the hub's `X-API-Key` is its own established contract (client sends it in `stage.js:317`, `face.py:85`), and the book's change does not touch or conflict with it. No hub change is implied.

Pack 6 table line 367 distinction: the remaining `X-API-Key` hit in the book is a generic scheme contrast, not a wrong example — that distinction holds for any hub citation; do not cite the table row as the hub's header and do not cite the hub's header as the book's example. Different scopes.

### Site 4 — NEW N1 (MEDIUM-HIGH): `toNodeHandler` imported from the wrong package — VERIFIED as a build requirement, not a live defect

Book prints `import { createMcpHandler, toNodeHandler } from "@modelcontextprotocol/server"`; per the notes' 6 Dec source check (ory, dev.to, Logto, devhunt, ohallo, MCP TS-server skill doc — unanimous), `toNodeHandler` comes from `@modelcontextprotocol/node`, which the book never mentions or installs. The unanimity claim is notes-carried (external sources not re-verified in this track).

Repo relevance: same greps as Site 2 — zero `@modelcontextprotocol`, zero TS MCP servers — so **N1 is not a live defect here. It is a build requirement for any future TS server PR.**

Corrected build requirement (state as the spec; do not paste the book's line):
```
npm install @modelcontextprotocol/server@^2.4.0 @modelcontextprotocol/node zod
import { createMcpHandler } from "@modelcontextprotocol/server";
import { toNodeHandler } from "@modelcontextprotocol/node";
```
Plus D12's pin floor: `@modelcontextprotocol/server >= 2.3.0`, `zod >= 4.6`.

### DT1 carry-forward (one grep each — no live counter-evidence found)

All still wrong / unchanged, per the notes' byte-identical diff; repo greps found zero counter-evidence (`extra.signal`, `35x`, `Mcp-Method` — zero hits in `hub/`, `tools/`, `spoke_kt/`):
- **C3** — Pack 1 `ping` v1-shaped — still wrong (book-only; no TS server to be affected).
- **C4** — Pack 9 tests reference undefined `client`/`url` — still wrong (book-only).
- **C5** — `"extra.signal"` v1 terminology — still wrong (book-only; no `ctx.mcpReq.signal`).
- **C8** — "35×" misattributed — still wrong (book-only).
- **C9** — 2026-07-28 wire changes never described — still wrong (decoder still drops the `Mcp-Method`/`Mcp-Name` row).
- **C10–C13** — unchanged (codemod ≠ migration; win32 reap; unsourced "2.5 s → <120 ms"; decoder still 22 rows, not a superset).
- **N2** — Subject metadata dropped — LOW, carried (book metadata only).
- **C14** — no TS MCP server exists — still a port target / greenfield spec; v1.1 changes nothing about the framing.

---

## DT2 — QA v1.2 delta (1 site)

### Q1 — Any `device_results.json` or equivalent today? VERIFIED: none — greenfield spec

Worktree-wide grep for `device_results`, `device-results`, `cold_start_ms` → **zero hits**. `docs/qa/` **does not exist** (no `docs/qa` directory at all; `docs/` holds setup/architecture guides only). The one `peak_rss_mb` hit is unrelated: `hub/scripts/benchmark_semantic_real.py:320` — a host-side RAG benchmark emitting `peak_rss_mb` into a benchmark result JSON (`generated_at`, `db`, `index`, `model`, `recall_at_5`…), not a device run. Naming coincidence, not a device-result artifact.

The actual device runner is `spoke_kt/scripts/device-test.ps1` (note: under `spoke_kt/scripts/`, not `tools/`). It is a debug instrumented-suite runner: wake/unlock/stay-on preconditions, `:app:connectedDebugAndroidTest --no-daemon`, parses JUnit XML from `app\build\outputs\androidTest-results\connected`, prints counts to console, writes a transient log to `$env:TEMP\pfg-device-test-<timestamp>.log`. It records **nothing** durable in-repo — no JSON, no timestamped result file, no `git_sha`, no `device_model`, no `android_api`, no `cold_start_ms`, no `status` field.

**Conclusion:** the v1.2 QA-M15 format is a **greenfield spec for Pathfinder**, not a fix to existing code. Nothing in the repo today produces, stores, or consumes a device-run record. Adopting it means creating `docs/qa/` and a writer from scratch (most naturally as a tail-step in `device-test.ps1` / the future TQ-D release-smoke script).

### Q2 — Does the v1.2 callout change TQ-D? VERIFIED: orthogonal — recording format, not acceptance criteria

TQ-D (audit #16) is the **new** `spoke_kt/scripts/device-smoke-release.ps1` implementing Pack 3 §3.2 against the **release** APK (`adb logcat -c`, `install -r app-release.apk`, `am start -W`, FATAL check). That script **does not exist yet** in the worktree (find for `*device-smoke*` → nothing). TQ-D is gated on Glenn's D3 decision.

`device-test.ps1` is the **debug** instrumented-suite runner; TQ-D explicitly says it stays untouched. The v1.2 callout's fields (`timestamp_utc`, `suite_name`, `device_model`, `android_api`, `git_sha`, `cold_start_ms`, `peak_rss_mb`, `status`) describe **what to record about a run**, not **how to run or gate one**. It adds nothing to TQ-D's acceptance criteria (green on a release APK on Glenn's device; deliberately-crashing build fails; `device-test.ps1` untouched).

What it *does* add: a standard record shape that TQ-D's script (and `device-test.ps1`) could emit when built — `suite_name` would distinguish `connectedDebugAndroidTest` runs from release-smoke runs in the same file, and `status` gives CI/release notes a machine-readable verdict. So: **orthogonal to TQ-D's gate, complementary as its output format**. No change to TQ-D's plan text is required; a one-line note ("emit the v1.2 QA-M15 record to `docs/qa/device_results.json`") can be appended when TQ-D is built, subject to D15's file-shape decision.

### Q3 — Flake-triage story: does v1.2 corroborate anything already written down? VERIFIED: no — D13 remains the sole authority

Grep for `quarantine` / `flake` across `docs/`, `AGENTS.md`, `RULES.md`, `.github/` → **only two hits**, both in `docs/pathfinder-god-checklist.md:139,148`: a historical note that one `DesignSystemSemanticsTest` a11y case "flaked on the first" run, with a JUnit XML/log reference. That is a run log entry, not a policy. No `quarantine` hit anywhere; no `24 h` / `24h` hit anywhere in `docs/`, `AGENTS.md`, `RULES.md`, `.github/`, `spoke_kt/scripts/`.

**Conclusion:** v1.2 corroborates nothing already written down in this repo — there is no existing quarantine/flake policy for it to corroborate. C4 as filed stands: the 24h number is back in the book **only for flakes inside the device-result context**; the standalone "Quarantine Policy (Zero Broken Windows)" callout is still gone. D13 (24h as a standing workspace rule) remains the sole authority for red builds generally. The checklist flake note is the only in-repo evidence that flakes have ever been observed — and it records no triage outcome, which is exactly the gap TQ-F (flake hardening, audit #16) and a written-down quarantine rule would close.

### Q4 — Single-file vs one-file-per-run (D15): recommendation for Pathfinder

**Recommend: adopt the v1.2 single accumulating `docs/qa/device_results.json` for now** (with the v1.2 field list verbatim + the notes' `status` enum `pass | fail | flaky | quarantined`).

Reasons, Pathfinder-specific: one device at a time (Moto G / BLU, `$SERIAL` substitution), runs are manual and infrequent (release smoke before tags; debug suite on demand), a single file is trivially diffable in a PR and trivially queryable (`jq` over one array). The merge-conflict risk the notes flag (concurrent device runs) does not exist here — there is no CI device farm and no second runner.

Caveat to record with the decision: if a second device lane ever appears (e.g. CI emulator runs alongside Glenn's physical runs, or the hub/vault starts recording device results per D15's note), revisit to one-file-per-run (`docs/qa/device_results/<timestamp>_<suite>.json`) before the single file grows merge-hostile. The field list is identical either way, so switching shape later costs nothing. Glenn decides; this is a recommendation only.

### DT2 carry-forward (as filed in notes / audit #16; one confirming grep each)

- **C1 — QA-M14 callout unchanged.** Byte-identical to v1.1 per the v1.1→v1.2 diff (26 lines total, one content site). Carried forward; no re-verification done.
- **C5 — Test-Data Builders STILL DROPPED.** Zero hits in v1.2 extraction; regression stands. D14 (keep as standing practice) stands.
- **C6 — Pack 3 §4 YAML still tag-pinned `@v4`.** Confirmed in worktree: `.github/workflows/ci.yml:23,50,82` (`actions/checkout@v4`), `ci.yml:73` (`actions/upload-artifact@v4`), `.github/workflows/chain-eval.yaml:26` (`checkout@v4`). Still wrong vs Pack 9 §2's SHA-pinned template; resolution in favor of Pack 9 stands.
- **C7 — `--cov-fail-under=80` still a hard gate in three places in the book.** Ratchet rule stands as written. **Nuance from the confirming grep:** zero occurrences of `cov-fail-under` (or `--cov`) anywhere in the worktree at main — the book's hard gate is not currently encoded in repo CI; the ratchet remains a book-side recommendation awaiting TQ-G's coverage baseline (audit #16, TQ-G), not a live repo gate.
- **C8 — Everything else unchanged**, incl. SHA-pinned Pack 9 §2 template and the 20-row decoder. Carried forward.
- **C9 — TQ-M1 / TQ-M12 / TQ-M13 / TQ-M15 untouched by v1.2.** Carried forward as filed in audit #16.
- **C10 (NEW) — Title overstates the patch.** "Full QA-M14/QA-M15" with only M15 changed. Recorded so nobody cites the title as evidence M14 was revised. Placement PRs must be retitled "…(v1.2 Patched)" the way v1.1 updates were.
- **C3 — Typographic re-flow only** (Pack 9 p.1 footer trailing space). No content.

---

## Carry-forward table (combined)

| Item | Verdict in this delta |
|---|---|
| TS MCP C1 — Origin `startsWith` bypass (HIGH) | **FIXED** (Site 3). Port spec now paste-safe with N1 correction; hub gate itself still unbuilt (MB1-M1 open). |
| TS MCP C2 — Pack 3 omits `toNodeHandler` (HIGH) | **PARTIALLY FIXED** — adapter arrived, imported from the wrong package → NEW N1. |
| TS MCP N1 — `toNodeHandler` wrong package (MEDIUM-HIGH) | **NEW.** Build requirement for any future TS server PR, not a live defect here. |
| TS MCP C3 — Pack 1 `ping` v1-shaped | Still wrong. |
| TS MCP C4 — Pack 9 tests undefined vars | Still wrong. |
| TS MCP C5 — "extra.signal" v1 terminology | Still wrong. |
| TS MCP C6 — No SDK pin / CVE-2026-111770 (HIGH) | **FIXED** (Sites 1–2). Closed-for-Pathfinder: no TS surface here. |
| TS MCP C7 — Pack 6 header wrong for vault | **FIXED** (Site 4). Irrelevant-to-hub, not contradictory. |
| TS MCP C8 — "35×" misattributed | Still wrong. |
| TS MCP C9 — 2026-07-28 wire changes undescribed | Still wrong. |
| TS MCP C10–C13 | Unchanged. |
| TS MCP N2 — Subject metadata dropped | LOW, carried. |
| TS MCP C14 — No TS MCP server exists | Unchanged — still a port target / greenfield spec. |
| QA C1 — QA-M14 callout | Unchanged (byte-identical to v1.1). |
| QA C2 — QA-M15 callout | **FIXED** (storage + timestamp + suite name + example JSON). Greenfield spec for Pathfinder. |
| QA C3 — Typographic re-flow | No content. |
| QA C4 — 24h quarantine SLA | **PARTIALLY RESTORED** — 24h back for flakes only, inside the device-result context. |
| QA C5 — Test-Data Builders | **STILL DROPPED** — regression stands; D14 keep as practice. |
| QA C6 — Pack 3 §4 YAML tag-pinned `@v4` | Still wrong (confirmed in worktree `ci.yml`, `chain-eval.yaml`). |
| QA C7 — `--cov-fail-under=80` hard gate | Still printed; ratchet stands. Nuance: zero `--cov` hits in repo CI — not a live repo gate. |
| QA C8 — Everything else | Unchanged. |
| QA C9 — TQ-M1/M12/M13/M15 | Untouched by v1.2. |
| QA C10 — Title overstates patch | **NEW.** "Full QA-M14/QA-M15" with only M15 changed. |

---

## Implementation-PR plans (drafts only — Glenn decides; sequenced around open work)

Suggested order: **DT-A + DT-E first** (code-only, no decisions except D15's shape), then DT-F, DT-C after D5, DT-B/DT-D as notes, DT-G rides TQ-D.

- **DT-A — Hub DNS-rebinding gate (FastAPI port of v1.1 Pack 3).** New `BaseHTTPMiddleware` (or `TrustedHostMiddleware` + Origin check) in `hub/app/api/security.py`, mounted in `main.py` alongside the existing five: exact `urlparse` Origin hostname check (`http:` + `127.0.0.1`/`localhost` only) + exact-set `Host` check (`127.0.0.1:8000`, `localhost:8000`, `10.0.2.2:8000`, pinned LAN host if configured), 403 otherwise; non-browser clients (native Spoke, curl) unaffected since they send no Origin. Acceptance: a cross-origin simple POST from a web page gets 403 before any route runs; existing CORS allow-list untouched. Sequencing: independent of PR-C #58 and PR #71 — touches only `security.py`/`main.py`; do not route through either. Needs a hub test run (execution-risk hold — Glenn/CI).
- **DT-B — Future-TS-server build requirement note.** No code. When/if a TS MCP server is ever built in this repo: install line and corrected imports from N1 (`npm install @modelcontextprotocol/server@^2.4.0 @modelcontextprotocol/node zod`; `createMcpHandler` from `@modelcontextprotocol/server`, `toNodeHandler` from `@modelcontextprotocol/node`), pin floor `@modelcontextprotocol/server >= 2.3.0`, `zod >= 4.6`, plus the CVE-2026-111768/111771/GHSA-f897-62hf-6gxq sibling note. Attach to the v1.1 handbook PR's README, not as a separate PR.
- **DT-C — stage.js timeout (HJ-B half, unchanged by v1.1 except port target now verified-correct).** Add `AbortSignal.timeout()` to the `stage.js:320` `POST /map/generate` fetch (verified still timeout-less at `:320–330`; `fetchScene` has no `signal`, no in-flight guard). Pairs with server-side PR-E #61 `wait_for` bounds (MB2-MAJOR-1: `maps.py:147–175` passes no timeout; up to ~3×600 s). Sequencing: after D5; independent of PR-C #58 / PR #71. Browser + CI verification needed.
- **DT-D — Standing-correction attachment.** Every citation of Pack 1 `ping`, Pack 9 tests, Pack 5 cancel wiring, or Pack 2 "35×" carries C3/C4/C5/C8 respectively; every Pack 3 citation carries the N1 import correction. Documentation-only; rides on whichever PR places the v1.1 handbook (new draft PR off 804b345, per notes placement — PR #86 untouched).
- **DT-E — QA-M15 record emitter (greenfield, code-only, no decisions except D15's shape).** Add a tail-step to `spoke_kt/scripts/device-test.ps1` (and, when built, the TQ-D release-smoke script) that appends one JSON object `{timestamp_utc, suite_name, device_model, android_api, git_sha, cold_start_ms, peak_rss_mb, status}` to `docs/qa/device_results.json` (create `docs/qa/`; `device_model`/`android_api` from `adb shell getprop`; `git_sha` from `git rev-parse HEAD` on the laptop; `cold_start_ms` from `am start -W` TotalTime; `peak_rss_mb` from `dumpsys meminfo` PSS or the JUnit run; `status` ∈ `pass | fail | flaky | quarantined`). Acceptance: a run appends a valid record; file is committed with the run's PR; `jq` parses it. Sequencing: independent of PR-C #58 (blocked) and PR-B #71 (RED) — touches only `spoke_kt/scripts/` + new `docs/qa/`; but do not land until D15 is decided, and do not run it against a device from this VM (laptop-only execution).
- **DT-F — Flake-policy write-down (docs-only, no decisions beyond D16).** Record in `docs/` (or the QP tracking note) the 24h flake SLA as book-corroborated for flakes, with D13 cited as the authority for red builds generally; link the existing `docs/pathfinder-god-checklist.md:139` flake note as the first case the policy would have covered. Acceptance: one paragraph + citation; no code. Sequencing: after D16; independent of PR-B/PR-C; can land any time.
- **DT-G — TQ-D output-format note (one line, no plan change).** When TQ-D is built (post-D3), append "emit the v1.2 QA-M15 record" to its acceptance criteria. No work now; recorded here so the format isn't re-decided inside TQ-D.

Nothing above is sequenced through PR-C #58 (blocked) or PR-B #71 (RED).

---

## Decisions for Glenn (restated with delta evidence — none settled here)

- **D3 — Hub DNS-rebinding fix via FastAPI port of Pack 3.** Now with the v1.1 snippet shape + N1 correction as the port spec (DT-A). MB1-M1 re-verified still open. Recommend adopt — the gate is orthogonal to AS-M1 and costs legitimate clients nothing (audit #22's recommendation stands, now with a verified-correct port target).
- **D5 — `stage.js:320` POST `/map/generate` `AbortSignal.timeout()`** (audit #20 D2). Unchanged by v1.1 except the Pack 4 timeout shape now has a verified-correct port target; the SSE stream (`face.js:141`) remains a documented carve-out (idle detection, not a total timeout). Client timeout alone doesn't fix the ~30-min server hold — server bound (PR-E) + client timeout (HJ-B) are both needed.
- **D11 — Adopt the v1.1 Pack 3 snippet shape for hub/vault ports** (exact Host set + exact Origin parse + Bearer), with the N1 import correction applied.
- **D12 — Never paste the v1.1 import line.** Install must add `@modelcontextprotocol/node`. D2's pin floor stands (`@modelcontextprotocol/server >= 2.3.0`, `zod >= 4.6`); add the node package to it. Any future TS server PR must import the adapter from the node package.
- **D13 — The MEDIUM tail is untouched.** C3, C4, C5, C8, C9, C10–C13 are all still wrong in v1.1. Keep attaching the standing corrections to every citation of those packs; the v1.1 patch fixed the two HIGHs (C1, C6) and C7, and left the rest. Do not cite Pack 1's `ping`, Pack 9's tests, Pack 5's cancel wiring, or Pack 2's "35×" header without the correction attached.
- **D14 — Delta track, not a full re-audit.** This track; v1.0 findings stand as filed except C1/C6/C7 fixed and C2 partially fixed via N1.
- **D15 — Adopt the v1.2 QA-M15 format exactly as printed, or keep D11's one-file-per-run shape?** Delta evidence: no existing artifact to migrate (greenfield); single file is workable for one device / few runs with a revisit trigger if a second lane appears; `status` enum unstated by the book — notes recommend `pass | fail | flaky | quarantined`. Recommend: adopt field list verbatim, single file, notes' enum.
- **D16 — Can the book now be cited for the 24h number?** Delta evidence: yes, **for flakes only**, inside the device-result context (no in-repo policy exists for it to corroborate; the only flake evidence is the checklist note). D13 remains the authority for red builds generally. Do not claim the book restored the Quarantine Policy — it did not.
- **D17 — Delta track for the v1.2 lens.** This track. One content change site; everything else carried forward; no full re-audit needed.

**Carried, unchanged:** PR-C #58 go-ahead (still blocked); PR #71 merge-out-of-sequence vs wait (CI on `5509b5a` never seen).

---

## Known-unknowns (laptop / browser / CI only)

1. PR-C #58 content still blocked (execution-risk flag, head `7018a25`); DT findings are against main `804b345` only.
2. CI on PR #71 head `5509b5a` still unseen.
3. Whether the v1.1 Pack 3 snippet actually runs with the corrected import (no TS server here to try it; needs a real Node run — Glenn's laptop or CI).
4. Whether 2.4.0 is still latest today (notes say verified live 6 Dec; not re-checked in these tracks).
5. DT-A's 403 behaviour against the real Spoke/Command Center clients (needs a running hub + device/emulator).
6. DT-C's timeout value and the MB2-MAJOR-1 server-side bound (PR-E #61) interaction — needs a live `/map/generate` run.
7. The SDK's built-in `localhostHostValidation`/`localhostOriginValidation` guards vs the hand-rolled pair — book never mentions them; choice is for a future TS server author, not this track.
8. Whether any device run has **ever** produced a results file on Glenn's laptop (the `$env:TEMP\pfg-device-test-*.log` files are transient by design; JUnit XML lives under `app\build\` and is presumably gitignored — unverifiable from this VM).
9. Whether the `DesignSystemSemanticsTest` flake in `docs/pathfinder-god-checklist.md:139` was ever triaged/quarantined or just re-run green — the note records no outcome.
10. `cold_start_ms` measurability on the release-smoke path (`am start -W` TotalTime) is untested until TQ-D runs on a real device.
11. Suite actually green? Unverifiable — suite never run (execution-risk hold); all "asserts X" claims are read from test source.

---

## Cleanup verified

- Worktree `~/workspace/pfg-wave5-delta-worktree` removed (pruned). Main clone untouched and clean — still on `docs/handbooks-testing-qa-10pack-2026-12-04` at `3ec41bb` (PR #81's branch, as left by another agent). PR #58's branch never fetched/diffed/checked out. Hub suite never run. No merges, edits, commits, or pushes anywhere.
- Transparency: one git exec (worktree creation) tripped an execution-risk flag in the coordinator's session even though it completed successfully; both tracks were therefore run with plain file reads and grep only, no git commands inside the worktree. The 2.4.0-is-latest and N1-source-unanimity claims are notes-carried (verified live 6 Dec by the ingest), not re-verified in these tracks.
