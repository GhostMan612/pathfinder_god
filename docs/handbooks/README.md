# Windows Desktop Packaging Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 4 Dec 2026. Keep in repo so any agent working the hub can read the same source.

- `windows_desktop_packaging_complete_masterbook_11_1x8h.pdf` — Windows Desktop Packaging Complete 10-Pack Masterbook, all 10 packs, 21 pp (Packaging Formats & Strategy; MSVC/DLLs/Portable ZIPs; Inno Setup; MSIX & Microsoft Store; Code Signing & SmartScreen; Flutter/Python/Godot Windows; Paths/DPI/UAC/Defender; Auto-Updates & GH Releases; Windows CI/CD & WinGet; Master Index & Visual Gallery)

Fit here (hub only — the spoke is Android; AGENTS.md: native lane ends at assembleDebug, no release builds): Pack 6 (hub --onedir), Pack 3 (Inno for hub + Command Center), Pack 8 (GH Releases JSON banner first), Pack 9 (release.yml for the hub), Pack 5 (hub + Command Center exe unsigned today). The hub runs from C:\venv-hub + Start_*.bat today; the rules DB (44,620 FTS5 rows, gitignored, laptop-only) must never be bundled.

Corrections, verified in code: the Pathfinder Command Center IS the book's anti-pattern, live — tools/command_center/command_center.spec folds binaries into one EXE(...) with no COLLECT (PyInstaller --onefile shape) plus upx=True, console=False, ~48 MB single exe; Pack 6 calls --onefile the #1 Defender false-positive trigger. (The spec is otherwise careful: chat_history.json deliberately NOT bundled.) Pack 9's workflow pins windows-latest + Visual Studio 17 2022 — today's windows-latest is the VS 2026 image with no VS 2022 instance (copy the job shape, not the runner pin). The book's workflow examples are tag-pinned, not SHA-pinned — re-pin to full 40-char SHA per Glenn's recorded decision. No release.yml / signing config exists in this repo (chain-eval.yaml + ci.yml only).

Decisions for Glenn: D4 Command Center onefile → onedir? (single-file convenience vs the book's #1 Defender trigger); D5 hub packaging route (PyInstaller --onedir + Inno vs current C:\venv-hub + .bat launchers; rules DB never bundled); D1 signing route (Azure ~$10/mo vs SignPath free for OSS vs unsigned).

Working notes (tuned to this repo): `~/workspace/research_notes/windows-desktop-packaging-master-handbook-notes.md` (922 lines) on Phoenix's side.
