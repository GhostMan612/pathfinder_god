# Review findings — hub-ollama-host-idle-window (plan)

Artifact under review: `artifact-chain/plan/hub-ollama-host-idle-window.md` (DRAFT, 2026-11-28T16:37:58Z).
Governing artifacts: intent ACCEPTED D-0006 (2026-11-28T16:32:19Z), spec APPROVED D-0007 (2026-11-28T16:37:58Z), `artifact-chain/review/REVIEW.md`.
Reviewer is an independent pass; the reviewer did not draft this plan. No artifact, spec, intent, REVIEW.md, or code was edited.

## Machine gates

- `bash artifact-chain/evals/check-chain.sh artifact-chain` → `check-chain: OK — no orphan requirements or tasks.`
- MCP `sovereign-chain.chain_check()` → `{"ok":true,"passed":true,"findings":[],"notes":[],"note":"test/device-check traceability is a review-gate item; it is not machine-checked."}`

**No P0. There is no red gate and no orphan requirement/task.** Build gate G0 is not satisfied until the two P1 findings below are resolved or explicitly deferred by Glenn: the plan itself says "Builder does not start T1 until open P0/P1 findings are resolved or explicitly deferred by Glenn" (plan:26-29).

---

## P1-1 — T6 hub verification command fails from the documented working directory

**Evidence:** Plan T6 (line 123) specifies `C:\venv-hub\venv\Scripts\python.exe -m pytest tests/ -q`, while the plan's Verification gate section (lines 142-144) states commands are "run from `C:\pathfinder_god`". `C:\pathfinder_god\tests` does not exist (`Test-Path C:\pathfinder_god\tests` → `False`; glob `tests/**` → no files); the suite lives at `hub/tests/`. T1/T2 use root-relative paths (`pytest hub/tests/test_config_ollama.py -q`, line 53; `pytest hub/tests/test_solo_ws_stream.py -q`, line 68), so T6 is inconsistent with the rest of the plan and with `AGENTS.md` (`pytest hub/tests/`). Run as written, the hub gate collects nothing and returns a "file or directory not found: tests" error.

**What closes it:** Correct T6 to `C:\venv-hub\venv\Scripts\python.exe -m pytest hub/tests/ -q` when run from the repo root (or explicitly `cd hub` before `-m pytest tests/ -q`), and make the stated cwd consistent across T1/T2/T3/T6. Record the corrected command and its result in `VERIFY.md` (R10/A4).

## P1-2 — T1's "hermetic" config test is not specified to be isolated from the local `.env`

**Evidence:** `hub/app/config.py:25-30` sets `SettingsConfigDict(env_prefix="PFGOD_", env_file=".env", ...)`; pydantic-settings resolves `.env` relative to the working directory, and `hub/.env:1` currently contains `PFGOD_OLLAMA_HOST=http://127.0.0.1:11434` (confirmed by read; `.gitignore:23` → git check-ignore `hub/.env`). Plan T1 (lines 47-49) only says the test "monkeypatches the environment and reads `Settings`" — it does not require `monkeypatch.chdir(tmp_path)`, clearing ambient `PFGOD_*`, or creating a controlled `.env`. Consequently a literal implementation that calls `Settings()` in the hub cwd reads the real gitignored override: the "default is 11450" assertion depends on the very local file T1 edits, and the "env wins over `.env`" assertion is vacuous unless a stale `.env` value is actually planted. R3/A4 require a hermetic test with no live Ollama and a real precedence proof; the plan as written does not guarantee either.

**What closes it:** Amend T1 to require an isolated temp working directory with no `.env` and `PFGOD_OLLAMA_HOST` removed from `os.environ` for the default assertion, plus a temp `.env` carrying a stale value (e.g. 11434) with an env-var override (e.g. 11450 or a sentinel) for the precedence assertion; clear the `get_settings` lru_cache (`config.py:151`) if the cached singleton is touched. State explicitly that no daemon is contacted.

---

## P2-1 — T5 measurement ordering is circular / assumes an APK install no task provides

**Evidence:** Plan line 157: "T5's measurement requires T3 to be installed on the device; T6 is last." T6 (line 120) is the device smoke and "Requires: T1–T5 as applicable" (line 129); no task installs an APK (AGENTS.md: "Human runs Install/Run in Android Studio. Never commit APKs"). The measurement T5 actually needs (plan lines 107-109: last-frame and socket-close timestamps in `adb logcat`, LLM-phase timestamps in the Hub log) can be captured from the currently installed build and does not require T3's status frame or any new APK. As written, T5 waits on T3-on-device while the only device task (T6) waits on T5.

**What closes it:** State that the R7 measurement is taken from the currently installed build (no new APK required), and that a dated "no change" record in `VERIFY.md` with that evidence is a complete T5 exit (the plan's own "Done when" at lines 114-115 already allows this; spec R7/D3 require a measurement only to justify a *change*). Fix the parallelizable-work note at line 157 accordingly.

## P2-2 — T6 JDK fallback names a JDK that AGENTS.md says does not exist

**Evidence:** Plan lines 125-127: "set `$env:JAVA_HOME` to the lane JDK 17 (Studio's installed Temurin 17 if the documented path is reaped)". `AGENTS.md:37` states Studio's bundled JBR is OpenJDK 25 and "is deliberately not the lane JDK"; the lane JDK is the Temurin 17 at `C:\Users\612co\AppData\Local\Temp\opencode\jdk17\jdk-17.0.20.1+1` (AGENTS.md:37, `kotlin.jvmToolchain(17)`). There is no documented "Studio's installed Temurin 17" fallback.

**What closes it:** Remove the false parenthetical, or replace it with an explicitly documented Temurin-17 location; do not point an agent at the JBR 25. Keep `--no-daemon`.

## P2-3 — R2's "one authoritative endpoint" is not achieved across all docs carrying the 11434 claim

**Evidence:** R2/spec line 22 and T1 (lines 34-46) sweep only `AGENTS.md:35`, `docs/setup-hub-windows.md:18`, and `hub/README.md`. Two further docs still assert an Ollama 11434 listener: `docs/WHITEPAPER_ARCHITECTURE_v1.md:174` ("nomic-embed-text on `:11434` via Ollama") and `:455` ("`ollama serve` on `0.0.0.0:11434` (hub `.env` maps `127.0.0.1:11450`...)"). Other docs (`docs/troubleshooting.md:19-20`, `docs/LOCAL_GRUNT.md:14,23`, `SPEC_SHEET.md:53`, `RULES.md:199`) already agree on 11450. This does not break the build and the whitepaper is a historical v1/Flutter-era doc, so it is a file-or-defer item, not a blocker.

**What closes it:** Either add the whitepaper lines to T1's reconciliation list, or record a dated out-of-scope note in `VERIFY.md` tying it to the BP-06 WP-9 docs truth pass so the stale wording is not silently dropped.

---

## Checks performed with no finding

- **Spec trace / no orphan tasks:** R1→T1, R2→T1, R3→T1, R4→T2/T4, R5→T3, R6→T3, R7→T5, R8→T2/T3/T4, R9→T6, R10→T1/T2/T3/T6 (plan:137-138). Both machine gates green. No orphan, no task without a requirement.
- **T5 measurement gate:** "No change with evidence" is a valid completion path (plan lines 112-115); a timeout change is gated on a recorded measurement (lines 107-113), matching R7/D3 (`config.py:53` 600s LLM timeout vs client `HubTlsClient.kt:30-35` 60s read, 15s ping). No change made in the plan to the default timeout.
- **Safety / config:** T1 edits only gitignored `hub/.env` locally, does not change `hub/app/config.py:49`, does not commit the file (plan lines 34, 41, 150; `git check-ignore -v hub/.env` → `.gitignore:23:.env`). No secret, no cloud tier, no new dependency; no data/deletion path touched.
- **Boundary — additive `status` frame:** `Shared/openapi.yaml` is not modified by any task and T4 requires `git diff --exit-code -- shared/openapi.yaml` clean (plan:98-99). Kotlin `StreamEvent` (`HubWebSocketClient.kt:59-80`) is a `@Serializable` data class with `type: String` and the decoder uses `ignoreUnknownKeys = true` (`:112`), so `{"type":"status","stage":"narrating"}` parses without error; `stage` is simply dropped. `GmChatViewModel.kt:201-277`'s `when (event.type)` has no `else` branch, so an unknown type is a no-op — old clients keep working. No change needed to `StreamEvent` parsing for compatibility.
- **Existing hermetic WS tests:** Checked `hub/tests/test_solo_ws_stream.py` and `hub/tests/test_api.py`. The solo-turn tests assert *membership* and first/last frame (`test_solo_ws_stream.py:160-164, 220-226, 293-296, 322-325, 441-446`), not an exact full frame-type sequence; a `status` inserted immediately before narration (`solo_loop.py:781-802`, before `_structured_outcome` and `_narrate_turn` at `:904`) leaves `types[0]=="start"` and `types[-1]=="end"` intact. `test_api.py:210-224` covers the `/ask` path (`start`→`chunk`*→`end`), which T2 explicitly excludes (plan:64-65). No existing test needs updating; no P1 for omitted test updates.
- **Failure behavior:** The REST-fallback guard for opted-in turns exists at `GmChatViewModel.kt:283-293` (`if (processorsEnabled) { ... return@launch }`) and T3 says it stays (plan:84). `GmChatViewModelTest.kt:533-569` pins "opted in socket drop ... does not call REST fallback". R5/R6's distinct "thinking"/"stopped responding" states and the four fake-stream cases are all listed in T3 (plan:79-90).
- **D5 / smoke model:** T6 (plan:129-132) records the model used and explicitly does not change the default (spec line 29, `config.py:71` `model_chat = "qwen2.5:3b"`). No default-model change in the plan.
- **Docs:** The three docs named by R2 are the ones carrying the 11434 claim (`AGENTS.md:35`, `docs/setup-hub-windows.md:18`; `hub/README.md` carries no endpoint claim) and T1 schedules their reconciliation, including the conditional 11434→11450 proxy note (plan:42-46). `docs/api.md:191-202` solo-turn frame table lacks `status` and is correctly assigned to T4 (plan:92-100).

---

Author: council reviewer (independent pass, opencode subagent)
Model: opencode/hy4-flash-free
Timestamp: 2026-11-28T16:49:23Z
