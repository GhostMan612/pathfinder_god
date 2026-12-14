@echo off
REM ============================================================
REM As Above, So Below. As Within, So Without.
REM The Future Dictates the Past and the Past is Always Present.
REM ============================================================
REM Boot Ollama and the hub. Paths and addresses come from PFGOD_* settings:
REM   PFGOD_VENV         the hub's virtualenv folder (required)
REM   PFGOD_OLLAMA_PORT  Ollama's port (default 11450)
REM   PFGOD_OLLAMA_BIND  Ollama's listen address (default 127.0.0.1:PORT)
REM The hub reads PFGOD_HOST, the API key and TLS from hub\.env itself.
setlocal
echo Waking up the Pathfinder God...

if not defined PFGOD_VENV (
    echo PFGOD_VENV is not set. Point it at the hub's virtualenv folder, for example:
    echo     setx PFGOD_VENV "D:\path\to\your\venv"
    echo then open a new window and run this again.
    exit /b 1
)
set "PFGOD_PY=%PFGOD_VENV%\Scripts\python.exe"
if not exist "%PFGOD_PY%" (
    echo No python.exe under PFGOD_VENV: "%PFGOD_PY%"
    exit /b 1
)

cd /d "%~dp0hub"

REM Step 1: check Ollama's listen address, then boot it minimized.
set "OLLAMA_BIND_OK="
for /f "usebackq delims=" %%B in (`"%PFGOD_PY%" scripts\check_ollama_bind.py`) do set "OLLAMA_BIND_OK=%%B"
if not defined OLLAMA_BIND_OK (
    echo Ollama was not started: fix PFGOD_OLLAMA_BIND as shown above.
    exit /b 1
)
set "OLLAMA_HOST=%OLLAMA_BIND_OK%"
start "Ollama Brain" /MIN ollama serve

REM Step 2: start the hub through its own settings (bind, TLS, startup guard).
"%PFGOD_PY%" -m app.main
