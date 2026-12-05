# Android Gradle KTS / NDK / 16 KB Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 4 Dec 2026. Keep in repo so any agent working the spoke can read the same source.

- `android_gradle_kts_ndk_16kb_complete_masterbook_13_4qnk.pdf` — Android Gradle KTS / NDK / 16 KB Complete 10-Pack Masterbook, all 10 packs, 21 pp (Gradle KTS & Version Catalogs; Build Types & Product Flavors; BOMs/KSP/Convention Plugins; R8 Shrinking & ProGuard Rules; Android NDK/CMake/ABIs; Play Store 16 KB Compliance; APK/AAB Signing & Bundletool; Build Speed & Cache Isolation; Android CI/CD & Release Gates; Master Index & Visual Gallery)

Fit here (spoke only): Pack 1 (no libs.versions.toml anywhere), Pack 3 (BOMs/KSP), Pack 9 (CI/release gates). Packs 5/6 (NDK/16 KB) apply only if native code is added — the spoke is Kotlin-only as described. No release.yml or signing config exists in this repo.

Corrections: the Pack 6 CI script is BROKEN as written — strtonum() is a gawk extension; ubuntu-latest runners have mawk. Do not copy the script verbatim. Pack 9's workflow is tag-pinned (not SHA-pinned), has no paths: filter and no concurrency: cancel-in-progress.

Working notes (tuned to this repo): `~/workspace/research_notes/android-gradle-kts-ndk-16kb-master-handbook-notes.md` (1,142 lines) on Phoenix's side.
