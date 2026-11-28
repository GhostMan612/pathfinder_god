# Re-check findings — hub-ollama-host-idle-window (amended plan, R2)

Artifact under review: `artifact-chain/plan/hub-ollama-host-idle-window.md`, amended 2026-11-28T16:50:39Z (line 3, line 210).
Prior findings: `artifact-chain/review/findings/2026-11-28-hub-ollama-host-idle-window.md` (0 P0, 2 P1, 3 P2).
Reviewer remains an independent pass; the reviewer did not draft or amend the plan. No plan/spec/intent/REVIEW.md/code was edited.

## Machine gates (re-run)

- `bash artifact-chain/evals/check-chain.sh artifact-chain` → `check-chain: OK — no orphan requirements or tasks.`
- MCP `sovereign-chain.chain_check()` → `{"ok":true,"passed":true,"findings":[],"notes":[],"note":"test/device-check traceability is a review-gate item; it is not machine-checked."}`

## Closure of prior findings

| Finding | Status |
|---|---|
| P1-1 — T6 hub pytest command | **CLOSED** |
| P1-2 — hermetic config test isolation | **CLOSED** |
| P2-1 — T5 measurement ordering | **CLOSED** |
| P2-2 — JDK fallback | **CLOSED** |
| P2-3 — whitepaper 11434 claims | **CLOSED** |

### P1-1 — CLOSED

Evidence: plan lines 151-153 now read "Hub, from the repo root `C:\pathfinder_god`: `C:\venv-hub\venv\Scripts\python.exe -m pytest hub/tests/ -q` (0 failures, no live Ollama)." This matches T1 (line 78: `pytest hub/tests/test_config_ollama.py -q`), T2 (line 93: `pytest hub/tests/test_solo_ws_stream.py -q`) and `AGENTS.md` (`pytest hub/tests/`). The bad `pytest tests/ -q` command is gone, and the stated cwd (line 174) is consistent with the path.

### P1-2 — CLOSED

Evidence: plan lines 69-74 now require a hermetic test isolated from machine state: `monkeypatch.chdir(tmp_path)` into a directory with no `.env`, removal of `PFGOD_OLLAMA_HOST` from `os.environ`, assertion of the 11450 default, then a planted temp `.env` with stale `PFGOD_OLLAMA_HOST=http://127.0.0.1:11434` plus an explicit assertion that an environment override (sentinel or 11450) wins; `get_settings` lru_cache cleared if the cached singleton is touched; "Never contact a live Ollama." All elements requested by the finding are present (the ambient variable that affects `ollama_host` is named explicitly; other `PFGOD_*` keys cannot change this assertion).

### P2-1 — CLOSED

Evidence: T5 line 128-129 now says "Requires: a recorded measurement taken from the currently installed build; no new APK is required for the measurement and it does not wait on T3" (the former `Requires: T2, T3, ...` precondition is removed). Lines 141-143 add "The 'no change' exit is a complete T5 completion, not a deferral." The parallelizable-work note at lines 189-191 now states the same and closes the circular dependency. Spec R7/D3 still gate any timeout change on a recorded measurement; no timeout change is assumed by the plan.

### P2-2 — CLOSED

Evidence: T6 lines 154-159 name the lane JDK 17 at the AGENTS.md path (`C:\Users\612co\AppData\Local\Temp\opencode\jdk17\jdk-17.0.20.1+1`) and a reaped-path fallback at `C:\android\Android Studio\jbr\jdks\eclipse_adoptium-17-amd64-windows.2`, explicitly "**not** Studio's JBR 25." Verification performed this pass: that fallback path exists and its `bin\java.exe -version` reports `openjdk version "17.0.21"` / `OpenJDK Runtime Environment Temurin-17.0.21+9`; the `release` file says `IMPLEMENTOR="Eclipse Adoptium"`, `IMPLEMENTOR_VERSION="Temurin-17.0.21+9"`. Studio's `jbr\bin\java.exe` reports `25.0.4`. The named fallback is genuinely Temurin 17 and the forbidden JBR 25 is correctly excluded.

### P2-3 — CLOSED

Evidence: T1 lines 66-68 add "Sweep `docs/WHITEPAPER_ARCHITECTURE_v1.md:174,455` as well: either reconcile those two 11434 claims or file a dated out-of-scope note in `VERIFY.md` tying them to the BP-06 WP-9 docs truth pass. Do not silently drop them." Both cited lines were confirmed earlier to carry 11434 wording (`docs/WHITEPAPER_ARCHITECTURE_v1.md:174,455`).

## New-contradiction checks — no new finding

- Review disposition (lines 24-40) accurately lists all five prior findings, their dispositions, "No finding was deferred", and correctly states this is a plan amendment, not a spec reversal. No intent/spec gate was silently rewritten; D-0006/D-0007 remain the governing decisions.
- G0 (lines 42-48) now points to this r2 findings file and keeps "Builder does not start T1 until open P0/P1 findings are resolved or explicitly deferred by Glenn. Owner: reviewer, not builder." No weakening of the gate.
- R-to-task trace (lines 169-170) is byte-for-byte unchanged: R1→T1; R2→T1; R3→T1; R4→T2,T4; R5→T3; R6→T3; R7→T5; R8→T2,T3,T4; R9→T6; R10→T1,T2,T3,T6. D1–D5 references in tasks are unchanged (D1/T1, D2/T2, D3/T5, D4/T3, D5/T6). Both machine gates green; no orphan requirement or task.
- Verification-gate and commit sections (lines 172-182) unchanged: no run has happened yet; explicit paths only; gitignored `hub/.env` stays local; no push to `main` without Glenn.
- Non-blocking note (not a finding): T1's "Files:" line (53-56) does not list `docs/WHITEPAPER_ARCHITECTURE_v1.md` or `VERIFY.md` even though the new bullet names them; the bullet is explicit and `VERIFY.md` is treated as a record file elsewhere (T6), so the sweep is still actionable. Builder may tidy the Files list for clarity.

## Result

**No findings.** All five prior findings are CLOSED and no new contradiction was introduced.

**Build-gate statement:** G0 is satisfied — no open P0 or P1, both machine gates green, spec trace intact. The builder may start T1 (and T2 in parallel per lines 186-187). Nothing may be committed or pushed without Glenn's explicit approval, and all claimed verification (R10/A3–A8) must still be executed and recorded in `VERIFY.md`; this review does not satisfy any runtime, device, or integration gate.

---

Author: council reviewer (independent pass, opencode subagent)
Model: opencode/hy4-flash-free
Timestamp: 2026-11-28T16:54:28Z
