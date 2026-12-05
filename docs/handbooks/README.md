# Offline Document Publishing Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 5 Dec 2026. Keep in repo so any agent working the hub can read the same source.

- `offline_document_publishing_complete_masterbook_3_h06h.pdf` — Offline Document Publishing & Export (PDF, EPUB3, DOCX & Print) — Complete 10-Pack Masterbook, all 10 packs, 12 pp (A4; Pack 10 sits first in file order, 3 pp, then Packs 1–9 at 1 pp each). Packs: 1 Canonical Manuscript AST; 2 Android PdfDocument; 3 CSS Paged Media & Engines; 4 EPUB 3.3 Packaging; 5 OOXML .docx; 6 Trim, Bleed & Spine Math; 7 Fonts, 300 DPI & PDF/A; 8 Metadata & Bookmarks; 9 Preflight & Golden CI; 10 Gallery, Decoder & Index (4 architectures, 22-row decoder, 4 agent prompts, 10 Golden Rules).

Fit here: hub exports are JSON + SQLite .db, not documents (hub/app/api/campaign.py: /export (:243) returns application/json; /backup (:521), /export-db (:552) return databases). Pack 1/3 are a capability spec for a printable chronicle, not a description of current code.

Corrections: C2 — KDP spine calipers VERIFIED against KDP's own help page (white 0.002252", cream 0.002500", premium color 0.002347" — the book's dict matches KDP exactly). C10 — spec facts check out (mimetype is exactly 20 bytes; 6×9" = 8640 × 12960 twips; ISBN-13 check-digit formula standard; 5-part minimal DOCX package correct; dcterms:modified required by EPUB 3.3).

Decision for Glenn: D6 Pathfinder — printable chronicle export (Pack 1 + Pack 3), or keep JSON/.db only?

Working notes (tuned to this repo): `~/workspace/research_notes/offline-document-publishing-master-handbook-notes.md` (382 lines) on Phoenix's side.
