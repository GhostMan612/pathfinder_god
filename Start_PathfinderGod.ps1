# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================
# One-click boot for the whole Pathfinder God stack:
#   1. Ollama brain (ollama serve) on PFGOD_OLLAMA_BIND (default 127.0.0.1:11450)
#   2. Hub, started as `python -m app.main` so PFGOD_HOST, TLS and the
#      startup guard all come from hub\.env (no --host override here)
#   3. Command Center exe
# Safe to run more than once: it skips what is already listening.
#
# Settings read from the environment:
#   PFGOD_VENV         the hub's virtualenv folder (required)
#   PFGOD_OLLAMA_PORT  Ollama's port (default 11450)
#   PFGOD_OLLAMA_BIND  Ollama's listen address (default 127.0.0.1:PORT)

$ErrorActionPreference = 'SilentlyContinue'
$repo = $PSScriptRoot
$hubDir = Join-Path $repo 'hub'

if (-not $env:PFGOD_VENV) {
    Write-Host 'PFGOD_VENV is not set. Point it at the hub''s virtualenv folder, for example:'
    Write-Host '    setx PFGOD_VENV "D:\path\to\your\venv"'
    Write-Host 'then open a new window and run this again.'
    exit 1
}
$py = Join-Path $env:PFGOD_VENV 'Scripts\python.exe'
if (-not (Test-Path $py)) {
    Write-Host "No python.exe under PFGOD_VENV: $py"
    exit 1
}

# Snapshot campaign memory before the hub starts writing to it. The whole GM
# continuity - chronicle, combat scene, sessions, entity ledger - lives in this
# one file, and BP-07 Stage 4 made the hub write to it automatically.
& $py (Join-Path $hubDir 'scripts\backup_campaign.py') --keep 20

# Ollama has no auth, so its listen address is checked before it starts:
# IPv4 host:port only, never 0.0.0.0, IPv6 or the hub's Wi-Fi address.
Push-Location $hubDir
$ollamaBind = & $py 'scripts\check_ollama_bind.py'
$bindOk = $LASTEXITCODE -eq 0
Pop-Location
if (-not $bindOk -or -not $ollamaBind) {
    Write-Host 'Ollama was not started: fix PFGOD_OLLAMA_BIND as shown above.'
    exit 1
}
$ollamaBind = "$ollamaBind".Trim()
$ollamaPort = [int]($ollamaBind.Split(':')[-1])
$env:OLLAMA_HOST = $ollamaBind

# 1. Ollama
if (-not (Get-NetTCPConnection -LocalPort $ollamaPort -State Listen)) {
    Start-Process -FilePath 'ollama.exe' -ArgumentList 'serve' `
        -WorkingDirectory $repo -WindowStyle Minimized
}

# 2. Hub
if (-not (Get-NetTCPConnection -LocalPort 8000 -State Listen)) {
    Start-Process -FilePath $py -ArgumentList '-m','app.main' `
        -WorkingDirectory $hubDir -WindowStyle Minimized
}

# Wait for the hub to listen. It may listen on loopback or on PFGOD_HOST only,
# so ask the hub's own settings which address to try. A TCP connect works the
# same with or without TLS.
Push-Location $hubDir
$probeHost = & $py -c "from app.config import Settings; print(Settings().host)"
Pop-Location
$probeHost = "$probeHost".Trim()
if (-not $probeHost -or $probeHost -eq '0.0.0.0') { $probeHost = '127.0.0.1' }
$ok = $false
1..60 | ForEach-Object {
    if (-not $ok) {
        $tcp = New-Object System.Net.Sockets.TcpClient
        try {
            $tcp.Connect($probeHost, 8000)
            $ok = $true
        } catch { Start-Sleep -Seconds 1 } finally { $tcp.Close() }
    }
}
if ($ok) { Write-Host 'Hub is up.' } else { Write-Host 'Hub did NOT come up - see the minimized Hub window for the error.' }

# 3. Command Center
$cc = Join-Path $repo 'tools\command_center\dist\PathfinderGodCommandCenter.exe'
if (Test-Path $cc) { Start-Process -FilePath $cc }
