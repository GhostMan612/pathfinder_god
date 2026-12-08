# Pathfinder God — Windows Desktop Packaging Audit (9th lens)

**Date:** 4 December 2026 · **Baseline:** main `804b345f0b6c13c5fc0bc747cc0e1737a88d2af1`
("Merge pull request #56", PR-A ruff + ci.yml `.bin` fix, main CI fully green)
**Lens:** Windows Desktop Packaging Complete 10-Pack Masterbook
(notes `~/workspace/research_notes/windows-desktop-packaging-master-handbook-notes.md`,
922 lines, source `windows_desktop_packaging_complete_masterbook_11_1x8h.pdf`, 21 pp,
no date/version/metadata printed). **Scope: hub packaging only** — PyInstaller specs,
Windows launchers, staging, signing config, release practice, Windows workflows.
Hub app logic (FastAPI routes, solo loop, RAG) is morning-audit ground and was not
re-audited; the spoke is not audited (Android; AGENTS.md native lane ends at
`assembleDebug`, no release builds). **Method:** 5 parallel read-only tracks
(W1 Pack 6, W2 Pack 3/1/7, W3 Pack 5/8/9, W4 Pack 2/4/Defender, W5 dedupe +
corrections), all reading from a pristine worktree at `804b345` (removed after).
No edits, commits, pushes, or PRs; hub suite never run; spoke tests never run;
PR-C #58's branch never touched. Coordinator spot-verified the load-bearing
claims (spec lines, `config.py` paths, zero tags, zero `.iss`/`.wsb`/`.manifest`).

**Verdict: NOT RECONCILED — no green light.**

**Deduplicated counts: 11 MAJOR, 10 MINOR, 1 decision-grade item.**
(The onefile/UPX shape is filed as decision-grade per the brief, not as a defect.)
No finding here changes the severity of any finding in the eight earlier audits,
and no earlier plan's content changes. Every PR-A–PR-M / KP / DP / GP / QP / K10 /
PP / MP plan stands as written.

**What this audit is, in one sentence:** the hub has no packaging at all (venv +
`.bat` launchers), the one shipped Windows binary is an unsigned, hand-built,
gitignored ~48 MB onefile exe that cannot start the hub on a clean PC without the
repo tree and a venv, and there is no signing config, no release workflow, no hash
verification, no update check, no Windows CI job, and no agreed version to tag.

---

## 1. Headlines

1. **The shipped Windows exe cannot start the hub on a clean PC (WP-M4).**
   The ~48 MB `PathfinderGodCommandCenter.exe` only spawns source `app.main` from
   the repo via a venv Python (`services.py:136-140`); a clean PC with only the exe
   gets `"venv python not found"`. Its frozen repo-root branch
   (`parents[3]` from the exe path) silently mis-resolves if the exe is relocated.
2. **Hub writable state lives next to the install (WP-M2), and the Command Center
   writes logs + chat history into its own install tree (WP-M3).** `config.py:18-19`
   anchors `data_dir` at `<repo>/data`; `services.py:69,118` and `main.py:76` put
   logs and `chat_history.json` under the install tree. A per-machine install
   under `C:\Program Files` makes startup writes fail with Access Denied — and the
   chat-history loss is silent (bare `except: pass`).
3. **CWD-relative resolution (WP-M5).** `hub/app/rag/search.py:39-40` resolves the
   rules DB from bare relative `"data"` and `config.py:27` loads `.env` relative to
   CWD; on file double-click CWD is `C:\Windows\System32`, so rule lookup silently
   finds no DB and settings silently don't load.
4. **No signing, no hashes, no updates, no Windows CI, no version truth
   (WP-M6–M11).** Zero signing refs repo-wide; zero `SHA256SUMS` / `gh release` /
   update-check hits; all 8 CI jobs run `ubuntu-latest`, zero `windows-*` runners;
   the exe is gitignored and built by hand on Glenn's laptop with no published
   hash; six independent `0.1.0` version literals contradict `RELEASE_NOTES.md`
   (newest entry v0.6.4, 2026-09-14) and there are zero git tags.
5. **The onefile shape is a decision, not a bug (WP-D1).** The spec folds
   everything into one `EXE(...)` with no `COLLECT`, `upx=True`, `console=False`.
   Pack 6 calls `--onefile` the #1 Defender false-positive trigger and UPX a
   second AV heuristic. Single-file convenience vs Defender risk is Glenn's call.
6. **Two corrections to other audits' phrasing, one to the notes' internal
   consistency.** The Docker audit's "/data comes from `parents[2]` arithmetic"
   is wrong (it comes from compose `PFGOD_DATA_DIR=/data` + volume); the notes'
   §9 vs §11 contradict each other on `windows-latest` (VS 2022 present vs the
   VS 2026 image with no VS 2022 instance) — §11 correction #1 governs.

---

## 2. MAJOR findings (11)

### WP-M1 — No staging folder, no installer, no packaging for the hub at all
**VERIFIED.** 0 `*.iss` files; `grep -rniE 'Inno|ISCC|PrivilegesRequired|AppId'` =
0 hits repo-wide; no `installer/` or committed `dist/` directory; no
`package*.ps1` / `package*.py` / `build*.ps1` anywhere (only
`hub/scripts/build_*_rag.py`, which build RAG DBs, not packages). `.gitignore:70`
has `dist/` ignored, but nothing ever creates it. The hub ships as a venv +
launchers: `Start_God.bat` hardcodes `cd /d C:\pathfinder_god\hub` +
`C:\venv-hub\venv\Scripts\python.exe -m uvicorn app.main:app`;
`Start_PathfinderGod.ps1:14` hardcodes `Set-Location 'C:\pathfinder_god'` and
`C:\venv-hub\...` throughout. Every path is an absolute `C:\...` literal, so the
stack only works installed at exactly that location.
**Fix shape:** `scripts/package-hub.ps1` staging `dist/PathfinderGod-win64/`
(frozen hub `--onedir` + assets + `VERSION.txt`) → `installer/pathfinder_god.iss`
→ ZIP + Setup.exe + `SHA256SUMS.txt`. No AppId GUID exists — one must be
generated and locked from v1.0. → **WP-C / WP-D.**

### WP-M2 — Hub writable state lives next to the install, not %APPDATA%/%LOCALAPPDATA% (decoder row 3)
**VERIFIED** (paths in code; the per-machine failure itself is SUSPECTED — needs a
packaged Windows run, since no frozen hub exists to test).
`hub/app/config.py:18-19`: `REPO_ROOT = Path(__file__).resolve().parents[2]`;
`DEFAULT_DATA_DIR = REPO_ROOT / "data"`. Everything writable hangs off it:
`config.py:139` `semantic_index_path = DEFAULT_DATA_DIR / "semantic_rules.sqlite3"`;
`config.py:144` `campaign_state_path = DEFAULT_DATA_DIR / "campaign_state.json"`;
`hub/app/api/deps.py:19` and `hub/app/db/repos/base.py:302`
`settings.data_dir / "campaign.db"` (created at startup — `hub/app/main.py:45-48`
`CampaignRepository(...)` + `ensure_homebrew_schema(...)` in `lifespan`);
`hub/app/rag/misslog.py:25` `data_dir / "misses.jsonl"`;
`hub/app/telemetry.py:63` `_repo_root() / "data" / "misses.jsonl"`;
`hub/scripts/backup_campaign.py:29-30` `REPO_ROOT / "data" / "campaign.db"` and
`"data" / "backups"`. Zero `%APPDATA%` / `%LOCALAPPDATA%` / `platformdirs` /
`appdirs` refs in any hub/CC Python (only hits are unrelated laptop JDK paths in
`.opencode/` / `AGENTS.md`). `data/` in the worktree contains only `.gitkeep` +
`SCHEMA.md` — the DBs are laptop-only, gitignored (`.gitignore:4-8`).
**Why it breaks:** today this works only because the hub runs from source in
user-owned `C:\pathfinder_god`. Frozen `--onedir`, `__file__` sits in
`_internal\app\`, so `parents[2]` = install dir → `data/` = `<install>\data`; a
per-machine install under `C:\Program Files` makes every startup write
(campaign.db creation in `lifespan`) fail with Access Denied. Under `--onefile`
it would be worse: `__file__` is inside a `_MEI*` temp dir, so state would land
in `%TEMP%` and vanish on restart.
**Fix shape:** `data_dir` default → `%LOCALAPPDATA%\PathfinderGod\` (DBs, logs,
caches) with `%APPDATA%\PathfinderGod\` for small config; keep the
`PFGOD_DATA_DIR` override; migrate existing `data/campaign.db` on first run.
→ **WP-A.**

### WP-M3 — Command Center writes logs + chat history into its own install tree (decoder row 3)
**VERIFIED** (write paths in code; silent-loss behaviour VERIFIED in
`_save_chat_history`'s bare `except: pass`).
`tools/command_center/services.py:30` frozen branch:
`Path(sys.executable).resolve().parents[3]` — assumes the exe sits at
`<repo>\tools\command_center\dist\...exe`, so `REPO_ROOT` = install dir. Then
`services.py:69,118` logs go to
`REPO_ROOT / "tools" / "command_center" / "logs" / f"{name}.log"` (opened append
in `start()`, `:77`), and `tools/command_center/main.py:76`
`CHAT_HISTORY_FILE = services.REPO_ROOT / "tools" / "command_center" / "chat_history.json"`
(written on every chat turn, `main.py:824-829`; failures silently swallowed).
`services.py:43-50` also falls back to hardcoded
`C:\venv-hub\venv\Scripts\python.exe` when no repo venv exists.
**Why it breaks:** per-machine install → `log_dir.mkdir(exist_ok=True)` (`:70`)
throws / log open fails on first hub start; chat history silently never persists.
Relocating the exe alone also breaks `parents[3]` arithmetic (wrong root;
`PFGOD_REPO_ROOT` env var required as escape hatch).
**Fix shape:** logs + `chat_history.json` →
`%LOCALAPPDATA%\PathfinderGod\CommandCenter\`; keep env override. → **WP-B.**

### WP-M4 — Command Center exe is not self-contained — it needs the repo tree + a venv to start the hub
**VERIFIED.** `tools/command_center/services.py:136-139`: `start_hub()` returns
`"venv python not found at {VENV_PYTHON}"` unless a venv Python exists, then runs
`[VENV_PYTHON, "-m", "app.main"]` with `cwd=HUB_DIR`
(`HUB_DIR = REPO_ROOT / "hub"`, `:35`). Resolution at `:39-50` prefers
`<repo>/venv`, then `<repo>/.venv`, then falls back to hardcoded
`C:\venv-hub\venv\Scripts\python.exe`. The hub itself is never bundled — the exe
only spawns source `app.main` from the repo. A clean PC with only the exe cannot
start the hub. The frozen repo-root branch at `:29-30`
(`Path(sys.executable).resolve().parents[3]`) assumes the exe sits at
`<repo>/tools/command_center/dist/` — a relocated exe (Desktop, Inno install dir)
silently mis-resolves the repo root, logs (`:66`), and chat history.
`PFGOD_REPO_ROOT` / `PFGOD_VENV_PYTHON` overrides exist in code but are
documented nowhere (zero hits in `docs/*.md`, `*.bat`, `*.ps1`).
**Fix shape:** freeze the hub `--onedir` and ship it in the same staging folder
as the CC exe (or make the CC spawn the frozen hub binary); drop the venv
dependency; resolve the root from the exe dir with a validated fallback and a
clear error; document the two env vars. → **WP-B.**

### WP-M5 — CWD-relative resolution: RAG DB path + `.env` (decoder row 9, DB variant)
**VERIFIED** in code; live impact SUSPECTED (needs a Windows run with the laptop's
real gitignored `.env` and a check of which served endpoints execute
`search.py:177/297/422`).
`hub/app/rag/search.py:39-40`: `def _data_dir() -> Path: return
Path(os.environ.get("PFGOD_DATA_DIR", "data"))` — bare relative `"data"`, no env
override on Windows. `resolve_rag_db_path()` (`:43-57`) then probes
`data/pathfinder_rag*.db` relative to CWD. On file double-click /
file-association launch, CWD is `C:\Windows\System32`, so rule lookup silently
finds no DB and falls back to the nonexistent `data/pathfinder_rag_v2.db`.
Standard launch CWD is `hub/`, so the search path looks in `hub/data/`
(nonexistent) instead of `repo/data/`. The rest of the hub anchors to
`Path(__file__).resolve().parents[2]` (`hub/app/config.py:18`, `db_paths` at
`:147`; hot path `hub/app/service.py:41` uses `settings.db_paths`) — two parallel
resolutions that disagree. Same CWD trap: `hub/app/config.py:27`
`env_file=".env"` (pydantic-settings resolves relative to CWD, so secrets/settings
silently don't load when launched from elsewhere). All launchers pin CWD to `hub/`
today (`services.py:137`, `Start_PathfinderGod.ps1` `-WorkingDirectory
'C:\pathfinder_god\hub'`, `Start_God.bat:8` `cd /d C:\pathfinder_god\hub`), so it
works — until any other CWD is used.
**Fix shape:** default `_data_dir()` and `env_file` to the `__file__`-derived
repo/install root (same helper as WP-M2), never bare `"data"` / `".env"`.
→ **WP-A.**

### WP-M6 — No code signing anywhere
**VERIFIED.** Zero hits repo-wide for `signtool`, `trusted-signing`, `SignPath`,
`azure.*sign`, `.pfx`, `CERT_PASS`, `AZURE_TENANT_ID` / `CLIENT_ID` /
`CLIENT_SECRET`. The only acknowledgement is an unanswered open question in
`docs/WHITEPAPER_ARCHITECTURE_v1.md:756`: *"Windows distribution for Command
Center: code-signing for SmartScreen on `dist/*.exe` — self-signed vs `signtool`
cost?"* The 7 hits for `signing|SmartScreen|codesign` are all non-signing: JWT
signing (`hub/app/config.py:120-122`), the COUNCIL authorship-signature convention
(`COUNCIL.md:129`), a secret-scan regex (`.opencode/tools/pg-repo-guard.ts:20`),
and `codesign_identity=None` in the PyInstaller spec (`command_center.spec:96`).
**Fix shape:** add `azure/trusted-signing-action` (or SignPath) step to the
release workflow; Glenn's D1 call (Azure ~$10/mo vs SignPath free-for-OSS).
→ **WP-E.**

### WP-M7 — No SHA256SUMS / hash verification of any release artifact
**VERIFIED.** Zero hits for `SHA256SUMS`, `Get-FileHash`, `gh release`, `attest`,
`winget`. The 82 `sha256|hashlib|checksum` hits are all API-key hashing
(`hub/app/api/security.py:43`), TLS SPKI pins, and content digests — none touches
a release artifact. `VERIFY.md:22` carries one sha256 of an unrelated file.
**Fix shape:** release workflow emits `SHA256SUMS.txt` for all assets + a
download-back-and-verify step (Pack 8 recipe). → **WP-F.**

### WP-M8 — No update mechanism of any kind
**VERIFIED.** Zero hits for `api.github.com`, `releases/latest`,
`update.*banner`. The hub does expose its version
(`hub/app/api/monitoring.py:379-383` `/version` returns `settings.version`), and
the Command Center displays it (`tools/command_center/main.py:187`
`f"version: {health.get('version', '?')}"`) — display only, never compared to
anything.
**Fix shape:** GH Releases JSON `/releases/latest` check + "update available"
banner in the Command Center (book's non-intrusive first step; WinSparkle /
Velopack downstream of D1). → **WP-G.**

### WP-M9 — No Windows CI job at all
**VERIFIED.** `.github/workflows/` contains exactly two files: `ci.yml`,
`chain-eval.yaml` (no `release.yml`). All 8 jobs run `ubuntu-latest` —
`ci.yml:21,47,80,102,122,160,180`, `chain-eval.yaml:24`. Zero `windows-*`
runners. The repo's only Windows distributable is therefore built by hand on
Glenn's laptop with no clean-VM build or smoke test.
**Fix shape:** add a `windows-2022` job (per notes correction #1, do not copy the
book's `windows-latest` pin) that builds the Command Center exe + clean-PATH
smoke test. → **WP-F.**

### WP-M10 — The shipped Windows exe has no repo provenance
**VERIFIED.** `tools/command_center/dist/` does not exist in the worktree;
`.gitignore:70` has `dist/`, and `git check-ignore` confirms
`tools/command_center/dist/PathfinderGodCommandCenter.exe` is ignored. Per
`docs/WHITEPAPER_ARCHITECTURE_v1.md:467` it is built locally via
`PyInstaller command_center.spec --clean` (~48 MB, launched by
`Start_CommandCenter.bat`). No CI builds it, no hash is ever published — users
run an unsigned, untracked, unreproducible binary. The "~48 MB" figure itself is
documented-only (`README.md:83`, `RELEASE_NOTES.md:103`, `AGENTS.md`) — the exe
is absent from the worktree, so its size could not be verified on disk at
`804b345`, and `git log -- tools/command_center/dist/` is empty (path never
tracked), so whether the laptop's copy is current or stale is unverifiable from
the repo.
**Fix shape:** build the exe in the WP-M9 Windows CI job and publish it as a
release asset with SHA256SUMS (WP-M7). → **WP-F.**

### WP-M11 — Version truth is fragmented and self-contradictory
**VERIFIED.** Six independent `0.1.0` literals, no single source:
`hub/pyproject.toml:3` `version = "0.1.0"`, `hub/app/__init__.py:7`
`__version__ = "0.1.0"`, `hub/app/config.py:33` `version: str = "0.1.0"`,
`spoke_kt/app/build.gradle.kts:20-21` `versionCode = 1` / `versionName = "0.1.0"`,
`shared/openapi.yaml:5` `version: 0.1.0`, `tools/chain-mcp/server.py:27`
`SERVER_VERSION = "0.1.0"`. Against those, `RELEASE_NOTES.md:3-6` states the
newest entry is **v0.6.4 (2026-09-14)** and that the notes "stop at the Flutter
era." No `VERSION.txt`, no root `pyproject.toml`, no tags (`git tag -l` empty,
`git describe --tags` → `fatal: No names found`, re-confirmed at `804b345`).
Any tag-first release contradicts something: tag `v0.1.0` contradicts the
release-notes history; tag `v0.6.5` contradicts all six live literals. The book's
`/DAppVersion` tag-injection has no version source to inject from.
**Fix shape:** Glenn picks the canonical version and the single source of truth
(tag); reconcile the six literals + `RELEASE_NOTES.md` in one commit. → **WP-F.**

---

## 3. Decision-grade item (not a defect)

### WP-D1 — Command Center is the book's `--onefile` anti-pattern, plus UPX
**VERIFIED.** `tools/command_center/command_center.spec:78-83` —
`EXE(pyz, a.scripts, a.binaries, a.zipfiles, a.datas, [], ...)` folds everything
into one exe with **no `COLLECT` anywhere in the repo**; `:89` `upx=True`,
`:90` `upx_exclude=[]`, `:92` `console=False`, `:85`
`name='PathfinderGodCommandCenter'`, `:98` `icon='app_icon.ico'`. Pack 6:
`--onefile` unpacks a compressed self-extracting bootloader into `%TEMP%\_MEI*`
on every boot — the #1 trigger for Windows Defender false positives plus
3-second startup lag; UPX packing is a second AV heuristic (decoder row 4).
Whether the shipped exe is actually UPX-packed and whether Defender flags it on
a real PC is SUSPECTED — the exe is not in the worktree and PyInstaller only
applies UPX if a UPX binary is on PATH at build time; needs Glenn's laptop.
The spec is otherwise careful: `chat_history.json` is deliberately NOT bundled
(`:20-22` comment — a `_MEIPASS` copy would go stale), only `sounds/` is bundled
(`:23-26`, 3 WAVs), `binaries=[]` (`:31`), and the `excludes` (`:63-71`) are
consistent with the hub running from the source venv, not the exe.
**Fix shape:** switch the spec to a `COLLECT`-based `--onedir` build
(`upx=False`) wrapped in Inno Setup; Glenn's call per notes D4, not a typo fix.
→ **WP-C / WP-D.**

---

## 4. MINOR findings (10)

### WP-m1 — Ollama resolved by bare name on PATH only, no pre-flight check
**VERIFIED.** `tools/command_center/services.py:133` — `start_ollama()` runs
`["ollama.exe", "serve"]` with no `shutil.which` check and no bundled Ollama;
same bare-name reliance in `Start_God.bat:5` and `Start_PathfinderGod.ps1:27`.
A clean PC without Ollama on PATH fails Start Ollama with a bare OSError message.
Mitigating: Ollama is a documented prerequisite (`docs/setup-hub-windows.md` §0).
**Fix:** `shutil.which("ollama.exe")` pre-check in `start_ollama()` with an
install-link message. → **WP-H.**

### WP-m2 — `hub/.env.example` ships Docker values and unprefixed keys
**VERIFIED.** `hub/.env.example:14-21` — `OLLAMA_HOST=http://ollama:11434`,
`PFGOD_DATA_DIR=/data`, plus `HOST` / `PORT` / `OLLAMA_MODEL` /
`OLLAMA_NUM_PREDICT` / etc. **without** the `PFGOD_` prefix that `Settings`
requires (`config.py:25`, `env_prefix="PFGOD_"`, `extra="ignore"`), so the hub
silently ignores them. The file header says "Copy to hub/.env" and
`docs/setup-hub-windows.md` §1 points at it — a verbatim copy on Windows yields
an unresolvable Ollama host and `/data` → `C:\data`. (Same unprefixed-`OLLAMA_HOST`
root cause as the Docker audit's D-F1/D-F2 — this is the Windows half of it.)
**Fix:** rewrite the example with `PFGOD_`-prefixed keys and Windows values
(`127.0.0.1:11450`, repo-relative data dir). → **WP-H.**

### WP-m3 — Command Center health check defaults to the wrong Ollama port
**VERIFIED.** `tools/command_center/hub_api.py:18` —
`os.environ.get("OLLAMA_HOST", "127.0.0.1:11434")` vs the hub default `11450`
(`hub/app/config.py:52`) and every launcher's `11450`. Masked on the standard
path because `Start_PathfinderGod.ps1:16` sets
`$env:OLLAMA_HOST='127.0.0.1:11450'` — but a bare `Start_CommandCenter.bat`
launch shows Ollama as down.
**Fix:** default to `127.0.0.1:11450`. → **WP-H.**

### WP-m4 — No Windows app manifest, version resource, or signing in the spec
**VERIFIED absent; DPI impact SUSPECTED.** `find -iname '*.manifest'` = 0 files;
`grep -rniE '\.manifest|PerMonitorV2|longPathAware|asInvoker|requestedExecutionLevel|dpiAwareness'`
= 1 hit, a false positive — `spoke_kt/.../MainActivity.kt:8`
`import android.Manifest` (Android, not Windows). `command_center.spec` has no
`manifest=` kwarg, no `version=` resource, no `.rc` file anywhere (0 `*.rc`
files), `codesign_identity=None` (`:96`). So the CC exe ships with only
PyInstaller's default embedded manifest: no PerMonitorV2 DPI declaration, no
`longPathAware`, no explicit `asInvoker`. Explorer shows no FileVersion; DPI /
long-path behaviour on a 4K laptop is unverified.
**Fix:** add a manifest (PerMonitorV2 + `longPathAware` + `asInvoker`) via the
spec's `manifest=` / `EXE(..., manifest=...)` or a `.rc` version resource; verify
with `mt.exe -inputresource` on a Windows build. → **WP-H.**

### WP-m5 — Hub has zero frozen-path handling (latent)
**VERIFIED.** No `_MEIPASS` / `sys.frozen` reference exists anywhere in `hub/app` —
`config.py:18` (`parents[2]` from `__file__`) would land in a `_MEIPASS` temp dir
under any future frozen hub build, pointing `data_dir` at read-only temp and
losing the rules DB (WP-M2's `--onefile` variant). Separately, zero `%APPDATA%` /
`%LOCALAPPDATA%` / `appdirs` hits in `hub/` or `tools/` — logs
(`services.py:66`), `chat_history.json` (`main.py:76`), `campaign.db`
(`hub/app/main.py:45`), `misses.jsonl` (`hub/app/telemetry.py:60-65`), and the
rules DB all write under the repo tree, which breaks under `C:\Program Files` or
MSIX VFS (Pack 7, decoder row 3).
**Fix:** when the hub is packaged (WP-M4's D5 route), add a `sys.frozen` branch
resolving the data dir from the exe dir / `%LOCALAPPDATA%\PathfinderGod`; keep
the dev path `__file__`-anchored. → **WP-A.**

### WP-m6 — Dead variables in the spec
**VERIFIED.** `command_center.spec:14-15` defines `HUB_DIR` and `VENV_PYTHON`
but neither is used by `Analysis` / `EXE` — the spec's `VENV_PYTHON` default
(`C:\venv-hub\...`) is inert; `services.py:39-50` carries the live resolution.
**Fix:** delete the dead lines or wire them. → **WP-H.**

### WP-m7 — No Sandbox / dumpbin / clean-PATH / Inno footprint
**VERIFIED.** Zero hits for `*.wsb`, `*.iss`, `dumpbin`, `ISCC`, `Inno`,
`makeappx`, `wingetcreate`, `Velopack`, `WinSparkle`, `appcast` (one `find`
returned nothing). Partially N/A — no C++ binary exists, so the `dumpbin` gate
has no target — but the clean-PATH smoke test does apply to the PyInstaller exe
(hidden venv/DLL leakage) and is missing.
**Fix:** `.wsb` Sandbox file + clean-PATH smoke step inside the WP-M9 Windows
job; `.iss` only once an installer is decided. → **WP-F.**

### WP-m8 — No WinGet path
**VERIFIED.** Zero `winget` hits; no package identifier exists anywhere. Blocked
behind WP-M6 / WP-M7 (WinGet requires a public HTTPS URL + SHA-256).
**Fix:** `wingetcreate update` after the first signed release; Glenn's call on
the identifier. → **WP-G.**

### WP-m9 — No SmartScreen / Defender warning in docs
**VERIFIED.** `SmartScreen|Defender|Windows protected|Windows Defender` across
the worktree returns only one line — the open question in
`docs/WHITEPAPER_ARCHITECTURE_v1.md:756` ("Windows distribution for Command
Center: code-signing for SmartScreen on `dist/*.exe` — self-signed vs `signtool`
cost?"). No first-run warning exists in `docs/`. Actual SmartScreen behaviour on
Glenn's PC is SUSPECTED (unsigned exe, Pack 5: hard blue screen on download).
**Fix:** document the expected SmartScreen/Defender prompt + "Run anyway" path in
`docs/setup-hub-windows.md` until signing lands. → **WP-H.**

### WP-m10 — Whisper first-run model download is undocumented; cache location unverified
**VERIFIED** (code) / **SUSPECTED** (Windows cache path). Whisper is a pip package,
not a binary (`hub/app/api/voice.py:38,205-208`,
`WhisperModel("tiny", device="cpu", compute_type="int8")`); the model is fetched
on first use to the HuggingFace cache default — cache location on Windows not
verified (suspected `%USERPROFILE%\.cache`), and the first-run download is
undocumented in the setup doc. The book's rule (never bake models into the
installer; download on first run to `%LOCALAPPDATA%` + verify SHA-256) is the
shape to follow, but the current cache is neither `%LOCALAPPDATA%` nor
SHA-verified.
**Fix:** document the first-run download + cache location; pin the cache to
`%LOCALAPPDATA%\PathfinderGod\models` with a SHA-256 check. → **WP-H.**

---

## 5. Corrections

### C1 — Notes §6 rebuild claim is stale in the D-M3 sense (already filed, not new)
The notes say "a fresh clone rebuilds it via `hub/scripts/rebuild_rags.py`".
`rebuild_rags.py:27` still runs only the v1 builders, while the consumed asset is
v2 (`hub/app/rag/search.py:57` prefers `pathfinder_rag_v2.db`; device extract is
the `.bin`). That is morning-audit **D-M3, already owned by PR-K #68** — not new
work. The notes' `data/pathfinder_rag.db` path itself is NOT stale for the laptop
hub DB: `rebuild_rags.py:24-25` (`LIVE_DB = DATA_DIR / "pathfinder_rag.db"`) and
`search.py:49-51` still use that name; the `1ada0b4` rename was the device asset
only (`spoke_kt/.../pathfinder_rag.db` → `pathfinder_rag_rules.bin`). The stale
device-asset `.db` citations live in `AGENTS.md:65`, `RULES.md:184`,
`docs/architecture.md:63,66-67`, `NOTICE.md:6,22` — already filed as **QA C5 (no
plan owns the doc line)**.

### C2 — Notes §9 vs §11 contradict each other on `windows-latest`
§9 ("What the book gets right") claims `windows-latest` already includes Visual
Studio 2022 + SDK tools; §11 correction #1 says `windows-latest` now resolves to
the VS 2026 image with **no VS 2022 instance** for the `Visual Studio 17 2022`
generator. §9's prose is stale relative to §11. No earlier Pathfinder audit
assumed `windows-latest` + VS 2022 (all spoke jobs are `ubuntu-latest`; GP-C names
no runner), so this corrects the notes internally and is prospective only: any
future `release.yml` copying Pack 9 must pin `windows-2022` or drop the VS
generator. For Pathfinder the generator half is N/A (no C++/CMake — packaging
would be PyInstaller + Inno only); only the runner pin matters.

### C3 — Tag-pin vs SHA-pin: already self-corrected in the notes, already covered repo-side
Book examples are tag-pinned (`actions/checkout@v4`,
`azure/trusted-signing-action@v0.5.0`); Glenn's recorded decision is full 40-char
SHA (notes §11 #2 says so). Repo-side instance already covered: **DP-D (D-m22)**
— all 16 action uses tag-pinned, zero SHA — with the decision still Glenn's
(**geo D5 / GP-D**). New only in the sense that the book adds
`azure/trusted-signing-action@v0.5.0` as a *future* template pin: if signing is
ever adopted it must be SHA-pinned per Glenn's decision. No repo code to change
today.

### C4 — Signtool snippet missing its certificate selector: already self-corrected, no Pathfinder surface
Notes §11 #3 flags it; the working path is the Azure action. Verified: zero
`signtool` / signing config in the repo — only the WHITEPAPER question
(`docs/WHITEPAPER_ARCHITECTURE_v1.md:756`). Nothing to file.

### C5 — Notes §6/§11 Pathfinder claims spot-checked against the worktree at `804b345`: all accurate, no correction
`command_center.spec`: `EXE(pyz, a.scripts, a.binaries, a.zipfiles, a.datas, [], …)`
with no `COLLECT`, `upx=True`, `console=False` — the `--onefile` shape as the
notes describe it. `chat_history.json` deliberately NOT bundled: spec `:20-22`
comment + `tools/command_center/main.py:76` reads it from `services.REPO_ROOT`.
Hub has no packaging: `Start_CommandCenter.bat`, `Start_God.bat`,
`Start_PathfinderGod.bat` exist at repo root; `docs/setup-hub-windows.md` exists
and documents manual `C:\venv-hub` setup (`:10-12, :38, :46, :54`). No `.iss`
anywhere: `git ls-files | grep -i '\.iss$'` empty at `804b345`. No `release.yml`,
`.wsb`, or app `.manifest` tracked either — absence is the G2-M5 gap, not a
notes error. Notes §9/§11 #6: "Pathfinder (`chain-eval.yaml` + `ci.yml`)" —
correct; "no release.yml" — correct.

### C6 — Correction to the Docker audit's phrasing: `/data` does not come from `parents[2]` arithmetic
The Docker audit's D-F2 discussion implies the in-container `/data` follows from
the `parents[2]` default. It does not: `hub/Dockerfile:9,25` sets `WORKDIR /app`
(so the unset default would be `/app/data`), and `/data` comes from
`docker-compose.yml:18` `PFGOD_DATA_DIR=/data` + volume `./data:/data`. The
Windows path has no such env override, so it resolves to the install-adjacent
`data/` (WP-M2). No plan changes — DP-A's fix (prefixed env var) is unaffected;
only the explanatory sentence is corrected.

### C7 — Notes §11 #18 (Inno Setup 6 pre-installed on GitHub-hosted Windows runners) is asserted, not verified from this VM
No runner access here; leave as the notes' claim, not a verified fact.

---

## 6. Already covered — cited, not re-filed

| Windows-lens item | Existing plan | What the Windows lens ADDS |
|---|---|---|
| Zero release/tag practice | **GP-C** (geo audit §6; needs Glenn's D4: `release.yml` vs manual tags) | Windows-specific content for GP-C's `release.yml`: `windows-2022` pin (C2), Inno build step, `SHA256SUMS.txt` over the exe/ZIP, Sandbox smoke before publish. GP-C as written is artifact-generic. |
| CI repair | **DP-D** (docker audit: D-F10 gating, D-F11 notify `needs:`, D-F12 chain-eval, D-F13 deploy, D-m18 pip pins, D-m20 `paths:`, D-m21 concurrency/timeouts, D-m22 SHA pins, D-m23 provenance/sbom) | Nothing new — except that a future Windows release job must inherit the same hygiene (SHA pins, `concurrency:`, `timeout-minutes`). Same for **GP-B**'s remainder (top-level `permissions:`, `retention-days: 7`, composite action for the duplicated LFS-verify/setup-java blocks). |
| Workflow hardening | **GP-B** (geo audit §6) | Nothing new; applies unchanged to any future `release.yml`. |
| Release gate (`lintVitalRelease` + ADB smoke) | **QP-I** (QA audit; needs Glenn's D5) | The ADB smoke is the Android analogue of the book's Windows Sandbox smoke (Pack 9 `.wsb` + `/VERYSILENT` install gate + clean-PATH launch). The Windows half has **no plan** — new ground (WP-F). |
| Release measurement | **K10-J** (10-pack audit §7; blocked on the release lane) | Nothing — K10-J is spoke/Android. The Windows exe likewise has no measurement plan (new ground if wanted). |
| GHCR image write-only | **DP-D + Glenn's G5 decision** (docker audit) | Nothing on the Docker side — but the parallel is the warning: a future Windows `release.yml` must not repeat the write-only pattern; it must publish only what a consumer (GH Release download, WinGet, Sandbox) actually consumes. GP-C's acceptance (published release + `SHA256SUMS.txt`) already guards this. |
| SHA pinning (16 tag-pinned uses) | **DP-D (D-m22) + geo D5** (decision Glenn's) | Nothing new; C3 above. |
| Chain-eval D-F12 | **DP-D + spec §7** (browser upload; **not** PR #69 — geo correction, restated in QA/MP/PP audits) | Nothing new. |
| `/ready` 503 (DP-B healthcheck dependency) | **PR-M #70** (spec §8) + **QP-B** (QA) | Nothing new. |

**New ground — Windows-lens items with NO existing plan:** Command Center
`--onefile` → `--onedir` (notes §13 **D4**; decoder row 4); hub packaging route
`--onedir` + Inno (notes **D5**); signing route Azure vs SignPath vs unsigned
(notes **D1** — blocks WinSparkle/Velopack per Pack 8, and instant SmartScreen
trust); Inno AppId GUID generation/lock + `release.yml` adoption (notes **D3**).
Also: Pack 4's "when NOT to use MSIX" rule (VST3/subprocess/socket apps → Inno,
not MSIX) describes the Pathfinder hub too (spawns Ollama + Python subprocesses,
local sockets) — so Inno/ZIP, not MSIX, is the route if packaging ever happens.
No PR-A–PR-M, KP, DP, GP, QP, K10, PP, or MP plan covers any of these.

---

## 7. Verified clean under the Windows lens

- **`chat_history.json` deliberately not bundled** —
  `tools/command_center/command_center.spec:20-22` (comment: a copy inside
  `_MEIPASS` is a temp dir that would go stale) + `tools/command_center/main.py:76`
  (reads from `services.REPO_ROOT`); also gitignored (`.gitignore:52`).
- **Rules DB gitignored, not bundled** — `.gitignore:4` (`data/*.db`), `:9`
  (`*.db`); worktree `data/` holds only `SCHEMA.md` (the 58 MB laptop DB is
  absent by design). No packaging exists that could bundle it. No `.db` /
  `.sqlite` in spec `datas` / `binaries` / `hiddenimports`; rebuild path
  confirmed: `hub/scripts/rebuild_rags.py` runs `build_rag.py` + `build_2e_rag.py`
  via `runpy`, writes `data/pathfinder_rag.db.new`, runs `PRAGMA integrity_check`
  before swapping in.
- **No `.pfx` / signing secret committed** — `git ls-files | grep -iE
  '\.pfx$|\.p12$'` empty; repo-wide grep for `.pfx` / `.p12` / `signtool` finds
  only the WHITEPAPER question (`docs/WHITEPAPER_ARCHITECTURE_v1.md:756`) and
  two test-only tempfiles (`HubTlsClientTest.kt:39`, `HubUnifiedTlsTest.kt:75`,
  both `File.createTempFile(..., ".p12")` — test fixtures, not committed certs).
  No signing config, cert, or secret exists anywhere. (The gap is absence, not
  exposure.)
- **TLS cert infra is not code signing** — `hub/scripts/make_hub_cert.py` +
  `spoke_kt/.../HubTlsClient.kt` (OkHttp SPKI pinning) is the self-signed hub TLS
  story; must not be mistaken for a signing story.
- **COUNCIL.md "Signing convention" is authorship attestation**
  (Author/Model/Timestamp), not Authenticode.
- **Nothing half-built or stale to clean up** — no `.iss`, `release.yml`, `.wsb`,
  or app `.manifest` tracked (`git ls-files` grep empty); `dist/` gitignored
  (`.gitignore:70`) and untracked; `tools/command_center/logs/` gitignored
  (`:51`).
- **Current distribution mechanism matches the notes** —
  `Start_CommandCenter.bat` launches
  `tools\command_center\dist\PathfinderGodCommandCenter.exe`;
  `Start_PathfinderGod.bat` delegates to `Start_PathfinderGod.ps1`;
  `docs/setup-hub-windows.md` documents the manual `C:\venv-hub` flow.
- **No secrets / build output tracked** (corroborates geo §5 + QA verified-clean):
  only safe `hub/.env.example` template plus five intentional `.filamat` assets.
- **No CWD-relative *asset* resolution** — `hub/app/api/stage.py:18`
  (`STATIC_DIR` from `__file__`), `hub/app/api/face.py:59-61` (templates/static
  from `__file__`), `tools/command_center/sfx.py:21-24` (`_MEIPASS` when frozen),
  `hub/app/db/portability.py:67` / `repository.py:33` (`schema.sql` from
  `__file__`). All read-only asset paths are exe/file-relative. (The CWD bug is
  in DB + `.env` resolution, WP-M5, not asset loading.)
- **No hub log files on disk** — no `FileHandler` / `RotatingFileHandler` /
  `basicConfig` file sink in `hub/app`; hub logs go to stdout/stderr (uvicorn
  console). Temp files are safe: `hub/app/api/campaign.py:601,672`,
  `hub/app/db/portability.py:190,690`, `hub/app/api/voice.py:338,387` all use
  `tempfile` (`%TEMP%`).
- **Atomic campaign-state writes** — `hub/app/state/campaign.py:72-77` writes
  `.tmp` + `fsync` + `os.replace`, the book's atomic-save pattern, already in
  place (target path is the problem, WP-M2, not the write pattern).
- **Pack 2 (MSVC/DLLs): NOT APPLICABLE — no C/C++ build exists.** `find` for
  `*.exe *.dll *.msi *.msix *.appx *.manifest CMakeLists.txt *.vcxproj *.sln`
  returns zero hits; `find` for `*.c *.cpp *.cc *.cxx *.h *.hpp *.rc *.iss *.wxs
  *.wsb` also zero; grep for `vcruntime|msvcp140|dumpbin|vc_redist|/MT|/MD`
  zero hits. `CMake` hits are only docs/agent notes explicitly *rejecting*
  native builds (`KOTLIN_PORT_SPEC.md:13,197`, `README.md:118`,
  `.opencode/agent/bp06-filament.md:76`, `docs/architecture.md:41`). Hub is
  Python, spoke is Kotlin/Android, pit materials are prebuilt `.filamat` —
  nothing to link with `/MT` or `/MD`, no `dumpbin` gate applies.
- **Pack 4 (MSIX/Store): NOT APPLICABLE — no Store target, and the hub is the
  book's own MSIX anti-pattern.** Grep for `msix|AppxManifest|makeappx|
  Add-AppxPackage|runFullTrust|winget` returns zero hits. Hub binds a LAN-wide
  local port (`hub/app/config.py:107-108` `host = "0.0.0.0"`, `port = 8000`;
  `hub/app/main.py:175` `uvicorn.run(app, host=settings.host,
  port=settings.port)`); the Command Center spawns local servers as subprocesses
  (`tools/command_center/services.py:54` `ManagedProcess`, `:78-84`
  `subprocess.Popen(... creationflags=CREATE_NO_WINDOW)`, `:128-129` Ollama/Hub).
  Handbook Pack 4 §4 verdict applies verbatim: apps that spawn external
  Python/Ollama servers or share local sockets/paths should use Inno/Portable
  ZIP, not MSIX (VFS redirection breaks shared sockets/paths). No MSIX work is
  warranted. (The only prebuilt native-ish files are Filament materials under
  `spoke_kt/app/src/main/assets/pit/` — Android, not Windows; the three stale r3
  files are already the morning audit's s-m1, not re-filed.)
- **No native Windows binaries tracked** — `git ls-files | grep -iE
  '\.(exe|dll|msi|msix|appx|manifest|vcxproj|sln)$'` returns nothing; the CC exe
  is gitignored via `dist/` and absent from the worktree. `.gitignore:70` is the
  sole packaging line (`dist/`, under "# ─── Python (hub) ───"); there are no
  `*.exe` / `*.dll` / `*.spec` lines — the exe is ignored only via the generic
  `dist/` rule, while `command_center.spec` **is** tracked. Intent is
  unambiguous and corroborated by `README.md:83` ("git-ignored, built via
  PyInstaller"): the spec is the shipped recipe, the exe is a local build product.

---

## 8. Ranked PR plans WP-A…WP-H (drafts only)

Suggested first batch: **WP-A + WP-H** (code-only, no decisions needed), then
**WP-B + WP-C** after Glenn's D5, then **WP-D / WP-E / WP-F** after D1/D3/D4.
Nothing is built; Glenn decides batch order and build authorization, as with
KP / QP / GP / DP / K10 / PP / MP. Workflow-file parts are draft-from-here /
Glenn-applies-it via browser, with the full YAML in the plan.

### WP-A — Hub data dir + frozen-path fix (WP-M2, WP-M5, WP-m5)
Move `data_dir` default to `%LOCALAPPDATA%\PathfinderGod\` (DBs, logs, caches)
with `%APPDATA%\PathfinderGod\` for small config; keep the `PFGOD_DATA_DIR`
override; add a `sys.frozen` branch (exe-dir / `%LOCALAPPDATA%` when frozen,
`__file__`-anchored dev path); make `_data_dir()` in
`hub/app/rag/search.py:39-40` fall back to `config.DEFAULT_DATA_DIR` resolved
absolute; make `env_file` absolute (`Path(__file__).resolve().parent.parent /
".env"`); migrate existing `data/campaign.db` on first run.
**Rules DB must never be bundled** — this plan touches packaging-adjacent paths
only; it adds no bundling and no `.db` to any spec.
**Acceptance:** a frozen hub started from a `C:\Program Files` path starts
without Access Denied; campaign.db, misses.jsonl, and semantic index land under
`%LOCALAPPDATA%`; rule lookup and `.env` load work from any CWD (including
`C:\Windows\System32`); existing `data/campaign.db` migrates once and is found.

### WP-B — Command Center self-containment (WP-M4, WP-M3)
Freeze the hub `--onedir` and ship it in the same staging folder as the CC exe;
make the CC spawn the frozen hub binary instead of a venv Python; move logs +
`chat_history.json` to `%LOCALAPPDATA%\PathfinderGod\CommandCenter\`; resolve
the repo/install root from the exe dir with a validated fallback and a clear
error (replace the `parents[3]` arithmetic); document `PFGOD_REPO_ROOT` /
`PFGOD_VENV_PYTHON` or remove them.
**Acceptance:** on a clean PC with only the staged folder, the CC starts the hub
with no venv and no repo checkout; logs and chat history persist under
`%LOCALAPPDATA%` after a per-machine install; relocating the install dir does not
silently mis-resolve paths.

### WP-C — One staging folder + portable ZIP + SHA256SUMS (WP-M1, WP-D1)
Add `scripts/package-hub.ps1` staging `dist/PathfinderGod-win64/` (frozen hub
`--onedir` + CC `--onedir` + assets + `VERSION.txt`, single source of truth from
the tag once WP-M11 is resolved); switch `command_center.spec` to a `COLLECT`
build with `upx=False`; emit a portable ZIP + `SHA256SUMS.txt` for every artifact.
**Rules DB must never be bundled** — explicit exclusion in the packaging script
plus a CI check asserting no `*.db` / `*.sqlite3` is present in staging
(`data/pathfinder_rag.db` is laptop-only, gitignored, rebuildable via
`hub/scripts/rebuild_rags.py`).
**Acceptance:** `package-hub.ps1` produces a staging folder + ZIP + SHA256SUMS
from a clean checkout; staging contains zero `*.db` files; the ZIP extracts and
the staged hub starts on a clean PC (WP-M4's acceptance, via WP-B).

### WP-D — Inno Setup installer (WP-M1, WP-D1)
Add `installer/pathfinder_god.iss` (Inno Setup 6, `PrivilegesRequired=lowest`,
`{autopf}` per-user install, LZMA2, locked AppId GUID — Glenn generates it),
fed from WP-C's staging folder; `/VERYSILENT /NORESTART` install + `unins000.exe
/VERYSILENT` uninstall verification. Depends on WP-C and on Glenn's D3.
**Acceptance:** ISCC.exe compiles the installer from staging; silent install +
silent uninstall pass on the Windows CI job (WP-F); upgrade over a previous
install does not duplicate the Add/Remove Programs entry (AppId locked).

### WP-E — Code signing (WP-M6)
Adopt a signing route per Glenn's D1 (Azure Trusted Signing ~$10/mo via OIDC,
or SignPath free-for-OSS — Pathfinder God is public); sign internal EXEs/DLLs
BEFORE ISCC.exe, then sign Setup.exe, always SHA-256 + RFC 3161 timestamp
(`http://timestamp.digicert.com`); verify with `signtool verify /pa` in CI. Do
NOT sign inside the spec with a local cert — set `codesign_identity` only via the
CI step, or sign the built exe post-build. Depends on D1.
**Acceptance:** every published exe/Setup.exe carries a valid timestamped
signature; `signtool verify /pa` passes in CI; no `.pfx` or secret is ever
committed (OIDC / cloud KMS only).

### WP-F — release.yml + version truth + GH Releases publish (WP-M7, WP-M9, WP-M10, WP-M11, WP-m7)
Tag-triggered `release.yml` (draft-from-here — workflow files are token-blocked
for this VM; Glenn applies it in his browser or on his laptop, with the full YAML
in the plan): `runs-on: windows-2022` (NOT `windows-latest` + VS 2022 — C2), all
actions SHA-pinned to full 40-char SHAs (C3), top-level `permissions:` +
`concurrency:` + `timeout-minutes` per DP-D/GP-B hygiene; builds the CC exe +
frozen hub on a clean VM; runs the hub suite + clean-PATH smoke test; stages ZIP
+ Inno Setup (WP-C/WP-D); emits `SHA256SUMS.txt`; publishes assets to a GitHub
Release; downloads the published asset back and verifies SHA-256 (Pack 8
recipe). In the same batch, reconcile version truth (WP-M11): Glenn picks the
canonical version and the single source of truth (tag); the six `0.1.0` literals
+ `RELEASE_NOTES.md` (v0.6.4) are reconciled in one commit and `VERSION.txt` is
generated from the tag at packaging time. Also adds the `.wsb` Sandbox file
(WP-m7) — device-gated, see §10.
**Rules DB must never be bundled** — the release job asserts zero `*.db` in
staging before publishing.
**Acceptance:** pushing a `v*.*.*` tag produces a published GitHub Release with
exe + ZIP + Setup.exe + `SHA256SUMS.txt`; the downloaded asset's SHA-256 matches
the local build; version displayed by `/version` and the CC matches the tag;
no tag is ever overwritten (a packaging fix ships as a new patch version).

### WP-G — Update banner + WinGet path (WP-M8, WP-m8)
GH Releases JSON `/releases/latest` check + "update available" banner in the
Command Center (non-intrusive first step; WinSparkle/Velopack downstream of the
D1 signing decision). After the first signed release, `wingetcreate update`
with Glenn's chosen package identifier (first submission is a new public listing
in `microsoft/winget-pkgs`).
**Acceptance:** a newer published release surfaces a banner in the CC linking to
the verified Release page; no update check runs before any release exists;
WinGet submission opens a PR with the correct SHA-256.

### WP-H — Packaging hygiene batch (WP-m1, WP-m2, WP-m3, WP-m4, WP-m6, WP-m9, WP-m10)
Small code-only items, no decisions needed: `shutil.which("ollama.exe")`
pre-check in `start_ollama()` with an install-link message; rewrite
`hub/.env.example` with `PFGOD_`-prefixed keys and Windows values
(`127.0.0.1:11450`, repo-relative data dir); default the CC health check to
`127.0.0.1:11450`; add a manifest (PerMonitorV2 + `longPathAware` + `asInvoker`)
and a version resource to the spec; delete the dead `HUB_DIR` / `VENV_PYTHON`
lines in the spec; document the expected SmartScreen/Defender prompt +
"Run anyway" path in `docs/setup-hub-windows.md`; document the Whisper
first-run download + pin its cache to
`%LOCALAPPDATA%\PathfinderGod\models` with a SHA-256 check.
**Acceptance:** each item verified by grep / a Windows launch: no bare-name
Ollama spawn without a pre-check; a verbatim `.env.example` copy works on
Windows; CC health check reports Ollama correctly on a bare CC launch; the built
exe shows a FileVersion in Explorer.

---

## 9. Decisions needed from Glenn

- **D1 — Signing route (notes D1, WP-M6).** Azure Trusted Signing (~$10/mo,
  OIDC, instant SmartScreen rep) vs SignPath (free for OSS — Pathfinder God is
  public) vs staying unsigned (SHA-256 + docs only). Blocks WinSparkle/Velopack
  (Pack 8) and instant SmartScreen trust. No cert or secret exists anywhere today.
- **D2 — Hub packaging route (notes D5, WP-M1/WP-M4).** PyInstaller `--onedir` +
  Inno for the hub, vs the current `C:\venv-hub` + `.bat` launchers. Rules DB
  must never be bundled either way.
- **D3 — Command Center onefile → onedir? (notes D4, WP-D1).** Single-file
  convenience vs the book's #1 Defender false-positive trigger (+ UPX). The exe
  is ~48 MB and already ships; changing shape is a real packaging decision, not a
  typo fix.
- **D4 — Inno AppId GUID + release.yml adoption (notes D3, WP-D/WP-F).** Generate
  and lock one GUID from v1.0; adopt the book's `release.yml` (tag-triggered,
  SHA-pinned actions, `windows-2022` — not `windows-latest` + VS 2022). Workflow
  files are token-blocked for this VM — draft-from-here, Glenn applies it.
- **D5 — Canonical version + single source of truth (WP-M11).** Six `0.1.0`
  literals vs `RELEASE_NOTES.md` v0.6.4 (2026-09-14) vs zero tags. Which version
  is real, and is the tag the source of truth?
- **D6 — Update mechanism (WP-M8).** GH Releases JSON banner first (recommended,
  non-intrusive) vs WinSparkle/Velopack later (downstream of D1)?
- **D7 — WinGet identifier + first submission (WP-m8).** Publish to
  `microsoft/winget-pkgs` after the first signed release, or skip WinGet?
- **D8 — PR-C #58 go-ahead (carried, still blocked).** The execution-risk flag
  still stands; M1+N7 remain unlanded and the merge loop cannot proceed past C
  without Glenn's explicit go-ahead. (Not this audit's finding — it bounds what
  any downstream report may claim as assessed.)
- **Carried, still unanswered:** morning S1 (LAN auth), D-M2 (openapi_client
  delete vs keep); Kotlin D1 (keyless-local auth), D2 (Hilt vs manual DI), D3
  (batch order), D4 (createSoloCampaign wire vs delete); Docker G1–G5; geo/CI-CD
  D1–D6; QA D1–D5; K10 D1–D10; Perf D1–D5; MCP D1–D8.

---

## 10. Known-unknowns needing Glenn's device / laptop (7)

1. **Win11 Pro vs Home on the Latitude 5400** — unverified (notes §11 #16).
   Windows Sandbox (`.wsb`, Pack 9) needs Pro; do not rely on the `.wsb` step
   until checked.
2. **Clean-PC smoke of the Command Center exe** — no clean-PC run exists anywhere
   in the audits; needs Sandbox or a clean PC (book Golden Rule 10 + decoder
   row 15).
3. **SmartScreen behaviour on the unsigned exe** — unsigned today (no cert, no
   signing decision — D1, Glenn's call); behaviour unobserved.
4. **Defender flagging of the onefile exe** — unobserved. The book names onefile
   + UPX as the #1 Defender false-positive trigger, but no flag has been
   recorded for this exe; also unverified whether the shipped exe is actually
   UPX-packed (PyInstaller applies UPX only if a UPX binary is on PATH at build
   time).
5. **Whether the ~48 MB exe in `tools/command_center/dist/` is current or stale
   — UNVERIFIABLE from the repo.** `git log` on that path is empty (never
   tracked); `dist/` is absent from the worktree and gitignored. The "~48 MB"
   figure traces to AGENTS.md, not to a measurement at `804b345`. Needs a laptop
   check: file date/size vs a fresh PyInstaller rebuild from the current spec
   (last spec change `7b9b10e`). Note the exe reads `chat_history.json` from the
   repo root (`main.py:76`), so a standalone exe without the repo checkout is
   itself an untested configuration.
6. **WP-M5 live impact** — which served endpoints execute `search.py:177/297/422`
   with no `PFGOD_DATA_DIR` set depends on the laptop's real (gitignored) `.env`;
   needs a Windows run to confirm.
7. **PR-C #58 content (M1+N7 WAL work)** — still blocked on the execution-risk
   flag; do not treat PR-C as assessed in any downstream report.

---

## 11. Process notes

- **Worktree removed; main clone untouched by this audit.** All reads came from
  the detached `804b345` worktree; the hub suite was never run; no edits,
  commits, pushes, or PRs anywhere; PR #74's branch and PR-C #58's branch content
  were never touched.
- **One track tooling note:** a read of `Start_PathfinderGod.ps1` tripped a
  runtime execution-risk flag during the W1 track; the track treated it as plain
  text only and executed nothing from the worktree. The file's contents as
  reported (absolute `C:\...` paths, `OLLAMA_HOST=127.0.0.1:11450`, hub via
  `C:\venv-hub\venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0
  --port 8000`, 60 s `/health` poll) are consistent with `Start_God.bat` and
  `docs/setup-hub-windows.md` as read from the same worktree.
- **PR #71 CI on head `5509b5a` still unchecked** — not this audit's job; the
  merge loop question stands (loop is stopped at PR-C in sequence; merging #71
  out of order vs waiting for the PR-C decision is Glenn's call).
- **Counts note:** W2's track report counts five MAJORs (W2-1–W2-5); W1's W1-2
  and W2's W2-4 are the same finding (exe needs repo + venv), W1-4/W1-5 and
  W2-5 are the same CWD-resolution finding, and W1-8/W2-6 are the same missing
  manifest — deduplicated here into WP-M4, WP-M5, and WP-m4 respectively.
  W3's W3-m2 (`codesign_identity=None`) is folded into WP-M6's evidence rather
  than counted separately; W4's W4-1 (UPX) is folded into WP-D1; W4's W4-2
  (unsigned) is folded into WP-M6, with its docs-warning angle kept as WP-m9.
