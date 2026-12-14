# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

"""Certificate pin shared by the hub and scripts/make_hub_cert.py (WO-03).

The Spoke pins the hub's SubjectPublicKeyInfo (OkHttp "sha256/<base64>").
The pin travels to the phone out of band: the hub logs it at startup and
the user types it into Settings. It is never served over the network.
"""
from __future__ import annotations

import base64
import hashlib
import logging
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

logger = logging.getLogger(__name__)


def compute_spki_pin(public_key) -> str:
    """RFC 7469 / OkHttp SubjectPublicKeyInfo SHA-256 pin."""
    spki_der = public_key.public_bytes(
        encoding=Encoding.DER,
        format=PublicFormat.SubjectPublicKeyInfo,
    )
    digest = hashlib.sha256(spki_der).digest()
    return f"sha256/{base64.b64encode(digest).decode('ascii')}"


def pin_for_cert_file(cert_path: Path) -> str:
    cert = x509.load_pem_x509_certificate(Path(cert_path).read_bytes())
    return compute_spki_pin(cert.public_key())


def log_transport(settings) -> None:
    """Startup lines about how phones reach this hub.

    With TLS on, log the pin of the served certificate. With a LAN bind and
    TLS off, warn once: the app sends its key only over HTTPS on the LAN.
    """
    from app.netguard import is_loopback_bind

    if settings.tls_enabled:
        if settings.tls_certfile and Path(settings.tls_certfile).is_file():
            logger.info("HUB_CERT_PIN = %s", pin_for_cert_file(settings.tls_certfile))
        return
    if not is_loopback_bind(settings.host):
        logger.warning(
            "TLS is off on PFGOD_HOST=%s: phones will not send the API key over plain HTTP. "
            "Generate a cert with scripts/make_hub_cert.py --san %s and set PFGOD_TLS_ENABLED=true.",
            settings.host,
            settings.host,
        )
