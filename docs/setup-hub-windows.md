# Hub setup — the laptop (Windows)

The hub is the Python service that acts as the Pathfinder God. It runs on your laptop
and serves the phone over your Wi-Fi (or your laptop's hotspot).

Your laptop is CPU-only, so we use **small** local models.

## 0. What you need

- Windows 10/11 and a Python virtualenv for the hub. Tell the start scripts
  where it is with the `PFGOD_VENV` environment variable (the folder that holds
  `Scripts\python.exe`), for example `setx PFGOD_VENV "D:\path\to\your\venv"`.
  Install extra packages into it with `"%PFGOD_VENV%\Scripts\python.exe" -m pip install <pkg>`.
- Ollama for Windows: <https://ollama.com/download>.

## 1. Install the model (the local LLM engine)

```powershell
# The hub reaches Ollama at 127.0.0.1:11450 (the config.py default)
# Environment variables win over hub/.env; verify with: curl.exe http://127.0.0.1:11450/api/tags
# If your daemon listens on another port, set PFGOD_OLLAMA_HOST explicitly.
ollama pull phi4-mini        # ~3.8B, the default (5-7 tok/s on i5)
ollama pull qwen2.5:3b       # optional: better tool-calling (8-11 tok/s Q4)
```

Sanity check: `ollama run phi4-mini "Say hello as a Pathfinder GM."`

> On this CPU expect a slow but usable pace. Long biographies take longer —
> there is no cloud dependency. Switch models with `PFGOD_OLLAMA_MODEL`
> (see `hub/.env.example`).

## 2. Rules database (already warm)

`data/pathfinder_rag.db` (44,620 FTS5 rows) lives **only on the laptop** and is
git-ignored. A fresh clone won't have it — either copy it from your machine or
rebuild from open sources:

```powershell
"%PFGOD_VENV%\Scripts\python.exe" hub/scripts/rebuild_rags.py
```

How the DB is built, where the sources come from, and licensing:
[`database.md`](database.md). Schema: [`../data/SCHEMA.md`](../data/SCHEMA.md).

## 3. Run the hub

Easiest — double-click **`Start_CommandCenter.bat`** at the repo root, then
**Services → Start Ollama → Start Hub**. Logs live in
`tools/command_center/logs/` — check them first when something fails.

Or in a terminal:

```powershell
cd hub
& "$env:PFGOD_VENV\Scripts\python.exe" -m app.main   # listens on PFGOD_HOST (127.0.0.1 by default)
```

`Start_God.bat` and `Start_PathfinderGod.bat` do the same: they start Ollama on
`PFGOD_OLLAMA_BIND` (default `127.0.0.1:11450`) and run `python -m app.main`, so
the bind address, the API key and TLS all come from `hub/.env`. Neither passes
`--host`.

Open <http://localhost:8000/docs> to try the API. `GET /health` shows the model
and which databases were found. On startup the hub advertises mDNS (`_pathfindergod._tcp`), but
the current Kotlin **Setup → Tether** UI does not have a discovery-picker
control; use the manual Hub URL field.

## 4. Let the phone reach it

The hub listens on one IPv4 address, loopback unless you name another. To let
the phone in, set these in `hub/.env` (values below are the documented
examples; use your own):

```
PFGOD_HOST=10.1.10.64                     # the laptop's Wi-Fi address
PFGOD_API_KEY_SHA256=<sha256 of the key>  # required for any non-loopback bind
PFGOD_ALLOWED_CLIENT_CIDRS=10.1.10.240/32 # the phone; 10.1.10.0/24 for the whole Wi-Fi
```

The hub refuses to start when `PFGOD_HOST` is not loopback and no key is set,
when it is an IPv6 address or a hostname (unless `PFGOD_ALLOW_IPV6=true`), when
it is link-local (169.254.x.x), or when it is not one of this machine's
addresses (a changed Wi-Fi lease looks like that). A device outside
`PFGOD_ALLOWED_CLIENT_CIDRS` gets 403 even with the key, and the phone still
needs the key: the list never replaces it. mDNS announces only `PFGOD_HOST`,
IPv4 only, on that one adapter.

The Host/Origin gate accepts loopback names, `PFGOD_HOST` and any name listed
in `PFGOD_ALLOWED_HOSTS` (an mDNS `.local` name or a Tailscale address). A
page served from some other private address is refused.

**Ollama has no authentication, so it listens on loopback only.** If WSL or
Docker on the laptop must reach the native Ollama, there are two options and
neither is the default: (a) `PFGOD_OLLAMA_BIND=192.168.50.1:11450` on the
GhostNet adapter (hand-set, so it stays put) with those clients on
`http://192.168.50.1:11450`, and `PFGOD_OLLAMA_HOST` set to the same URL for
the hub; or (b) WSL mirrored networking, where WSL reaches `127.0.0.1:11450`
directly (a `.wslconfig` setting you choose). Do not use the Hyper-V or WSL
adapter addresses (172.27.0.1, 172.28.32.1): Windows can renumber them after a
reboot. The start scripts refuse `0.0.0.0`, IPv6 and the hub's own Wi-Fi
address for Ollama.

Firewall and router changes for you to apply (nothing here changes them):
- If option (a) is on, limit inbound TCP 11450 to 192.168.50.0/24 and the
  WSL/Hyper-V ranges (172.27.0.0/20 and 172.28.32.0/20 today; they can change),
  block it on the Wi-Fi profile, and block inbound 8000 and 11450 over IPv6.
- Reserve the laptop's Wi-Fi address and the phone's address in the router.
  If either changes, update `PFGOD_HOST`, `PFGOD_ALLOWED_CLIENT_CIDRS` and the
  TLS certificate (see the HTTPS blueprint).

- Same Wi-Fi **or** the laptop's own hotspot both work.
- Windows Firewall must allow inbound **TCP 8000** (and 11450 only matters
  laptop-internally — the phone never talks to Ollama directly).
- The current app requires a manual Hub URL in **Setup → Tether**.
  On an emulator use `http://10.0.2.2:8000`; on a physical debug
  device use `http://<current-laptop-LAN-IP>:8000`.
- Release builds require a trusted **HTTPS** Hub endpoint for a real
  phone; debug builds permit cleartext LAN HTTP while developing.
  See [native Spoke setup](setup-spoke-android.md).

## Troubleshooting

- **Phone can't connect:** hub running? Same network? Firewall rule for 8000?
  Is `PFGOD_HOST` the laptop's current Wi-Fi address, and is the phone inside
  `PFGOD_ALLOWED_CLIENT_CIDRS`? See [`troubleshooting.md`](troubleshooting.md).
- **Hub exits at startup with a `PFGOD_HOST ...` message:** the startup guard
  refused the bind; the message names the setting to change.
- **`/health` shows `databases_found: []`:** the `.db` files aren't in `data/`
  — copy or rebuild them (step 2).
- **Generations are slow:** normal on CPU. Smaller model, or lower
  `PFGOD_OLLAMA_NUM_PREDICT`.
