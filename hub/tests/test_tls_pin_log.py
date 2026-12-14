# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

"""WO-03: the hub prints its certificate pin so a phone can be paired.

H4: a real phone could never reach the hub, because HTTPS needs a pin the
app can only get out of band and nothing printed it. These tests pin the
hub side of pairing: the pin is logged at startup, it matches the one the
cert script computes, the script writes under the data directory, and a
LAN bind without TLS says plainly that phones cannot send the key.
"""
from __future__ import annotations

import asyncio
import logging
from pathlib import Path

import pytest
from cryptography import x509

from app import main
from app.config import Settings
from tests.conftest import TEST_API_KEY

WIFI_HOST = "10.1.10.64"


def _key_hash() -> str:
    import hashlib

    return hashlib.sha256(TEST_API_KEY.encode()).hexdigest()


def _run_lifespan(monkeypatch, settings: Settings) -> None:
    import app.netguard

    monkeypatch.setattr(main, "settings", settings)
    monkeypatch.setattr(app.netguard, "host_is_local", lambda host: True)
    monkeypatch.setattr("app.discovery.start_advertisement", lambda *a, **k: False)

    async def go() -> None:
        async with main.lifespan(main.app):
            pass

    asyncio.run(go())


def _cert(tmp_path: Path) -> tuple[Path, Path, str]:
    from scripts.make_hub_cert import generate_hub_cert

    info = generate_hub_cert(
        cert_path=tmp_path / "tls" / "hub.crt",
        key_path=tmp_path / "tls" / "hub.key",
        extra_sans=[WIFI_HOST],
    )
    return Path(info["cert_path"]), Path(info["key_path"]), info["pin"]


def test_startup_logs_the_exact_pin_of_the_served_cert(tmp_path, monkeypatch, caplog):
    from app.tls_pin import compute_spki_pin

    cert_path, key_path, pin = _cert(tmp_path)
    s = Settings(
        data_dir=tmp_path,
        host=WIFI_HOST,
        api_key_sha256=_key_hash(),
        tls_enabled=True,
        tls_certfile=cert_path,
        tls_keyfile=key_path,
    )
    caplog.set_level(logging.INFO)
    _run_lifespan(monkeypatch, s)

    cert = x509.load_pem_x509_certificate(cert_path.read_bytes())
    assert compute_spki_pin(cert.public_key()) == pin
    lines = [r.getMessage() for r in caplog.records if "HUB_CERT_PIN" in r.getMessage()]
    assert lines == [f"HUB_CERT_PIN = {pin}"]


def test_cert_script_uses_the_shared_pin_function():
    import app.tls_pin
    import scripts.make_hub_cert

    assert scripts.make_hub_cert.compute_spki_pin is app.tls_pin.compute_spki_pin


def test_lan_bind_without_tls_warns_once_that_phones_cannot_send_the_key(tmp_path, monkeypatch, caplog):
    s = Settings(data_dir=tmp_path, host=WIFI_HOST, api_key_sha256=_key_hash(), tls_enabled=False)
    caplog.set_level(logging.WARNING)
    _run_lifespan(monkeypatch, s)

    warnings = [r for r in caplog.records if r.levelno == logging.WARNING and "TLS" in r.getMessage()]
    assert len(warnings) == 1
    assert "phones" in warnings[0].getMessage()
    assert "PFGOD_TLS_ENABLED" in warnings[0].getMessage()


def test_loopback_bind_without_tls_stays_quiet(tmp_path, monkeypatch, caplog):
    s = Settings(data_dir=tmp_path, host="127.0.0.1", tls_enabled=False)
    caplog.set_level(logging.WARNING)
    _run_lifespan(monkeypatch, s)
    assert not [r for r in caplog.records if "TLS" in r.getMessage()]


def test_cert_script_defaults_to_the_data_directory(tmp_path):
    from scripts.make_hub_cert import default_tls_paths

    cert, key = default_tls_paths(Settings(data_dir=tmp_path))
    assert cert == tmp_path / "tls" / "hub.crt"
    assert key == tmp_path / "tls" / "hub.key"


def test_cert_script_main_writes_under_data_dir_and_prints_the_pin(tmp_path, monkeypatch, capsys):
    import scripts.make_hub_cert as script

    monkeypatch.setattr(script, "_settings", lambda: Settings(data_dir=tmp_path))
    assert script.main(["--san", WIFI_HOST]) == 0

    cert_path = tmp_path / "tls" / "hub.crt"
    assert cert_path.is_file()
    assert (tmp_path / "tls" / "hub.key").is_file()
    cert = x509.load_pem_x509_certificate(cert_path.read_bytes())
    from app.tls_pin import compute_spki_pin

    assert f"HUB_CERT_PIN = \"{compute_spki_pin(cert.public_key())}\"" in capsys.readouterr().out
    sans = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    assert WIFI_HOST in [str(v) for v in sans.get_values_for_type(x509.IPAddress)]


def test_cert_script_help_shows_the_san_example(monkeypatch, capsys):
    import scripts.make_hub_cert as script

    with pytest.raises(SystemExit):
        script.main(["--help"])
    out = capsys.readouterr().out
    assert "--san" in out
    assert "PFGOD_HOST" in out
