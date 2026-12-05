# Android Security Hardening Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 4 Dec 2026. Keep in repo so any agent working the hub can read the same source.

- `android_security_hardening_complete_masterbook_3_lky8.pdf` — Android Security Hardening Complete 10-Pack Masterbook, all 10 packs, 21 pp (Secrets, Keystore & Cryptography; Network, TLS, OkHttp & WebView; Manifest, IPC, Storage & Release; Biometrics, CryptoObject & StrongBox; SQLCipher, Scoped Storage & Privacy; Deep Links, Intent Redirection, Tapjacking & Providers; NDK Memory Safety, JNI & ELF; OAuth2 PKCE, Passkeys & Sessions; Security Testing, R8 & SHA CI; Threat Gallery & Master Index). This is the 10-pack EXPANSION of the original 4-pack (Packs 1–3 reproduced verbatim; Packs 4–9 new; Pack 10 revised — 20-row superset decoder, all 13 original rows preserved + 7 new; Top 8 Golden Rules retained).

Fit here: Pack 2 (the direct LAN Ollama hit — 11450), Pack 6, Pack 8 (single-flight Authenticator, spoke-side), Pack 9 (SHA-pin gap matches the hub CI's tag-pinned + pip shape), Pack 10. The hub's authenticated REST 401s on the documented keyless local hub (get_current_user raises 401 with no key/JWT while websocket_authorized passes keyless) is the live auth split this book's Pack 8 speaks to.

Corrections: Pack 9's CI template has the same two gaps as the Gradle book's Pack 9 (no paths:, no concurrency:); its checkout SHA (11bd7190…) is the real v4.2.2 SHA. Pack 4's Play Integrity + key attestation demand a server-side verifier Glenn's apps don't have (offline-first). Pack 5's finally { passphraseBytes.fill(0) } reproduces IndiOSINT's confirmed SEC-H3 bug — do NOT paste it onto a SupportFactory (Room opens connections lazily, SupportFactory retains the passphrase).

Working notes (tuned to this repo): `~/workspace/research_notes/android-sec-master-handbook-notes.md` (836 → 1,914 lines) on Phoenix's side.
