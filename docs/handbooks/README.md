# Android Graphics Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 4 Dec 2026. Keep in repo so any agent working the spoke can read the same source.

- `android_graphics_complete_masterbook_17_vmh9.pdf` — Android Graphics Complete 10-Pack Masterbook, all 10 packs, 21 pp (Filament & .filamat PBR; Lottie & DotLottie; Compose Canvas, Path & AGSL; JankStats & FrameMetrics; Compose Layer & RenderEffect; Filament glTF, IBL & Picking; Compose Motion & Shared Elements; Surfaces, Vulkan & GLES; GPU Profiling & Screenshot QA; Master Index & Visual Gallery). This is the 10-pack EXPANSION of the original 4-pack (Packs 1–3 reproduced verbatim; Packs 4–9 new; Pack 10 revised).

Fit here (spoke): Pack 4 (JankStats & FrameMetrics — FIRST in-app frame measurement coverage in ANY set; window-level, applies to the spoke), Pack 5 (graphicsLayer/RenderEffect — fix direction for the spoke's drawWithCache use), Pack 7 (springs, sharedElement card→detail hero), Pack 9 (Paparazzi goldens for GodCard/DiceCanvas; gfxinfo p95 on Release). The spoke already uses drawWithCache (GodCard.kt) and Canvas (DiceCanvas.kt, GodLoadingBook.kt). Pack 6 (Filament glTF) has no fit here; Pack 8's Filament half has no fit here.

Corrections: the new 15-row decoder is NOT a superset of the 4-pack's 13-row decoder — 7 rows dropped (including the matc version-mismatch row — the single most important Filament survival rule — and the drawText row); both decoders are kept in the notes (§10.7). Pack 4's version pin is stale — book prints metrics-performance:1.0.0-beta01; stable 1.0.0 released 8 Oct 2025. Pack 7's shared-element example has a real code bug as printed (itemId undefined — fixed to "card-$id" in the notes). Pack 9 pins no Paparazzi version (stable 1.3.5, Oct 2026).

Working notes (tuned to this repo): `~/workspace/research_notes/android-gfx-master-handbook-notes.md` (757 → 1,697 lines) on Phoenix's side.
