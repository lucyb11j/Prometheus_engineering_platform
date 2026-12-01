"""
Implementación estándar TOTP (RFC 6238) para Autenticación Multifactor (FR-001).
Compatible con Google Authenticator, Microsoft Authenticator y Authy sin dependencias externas.
"""

import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote


def generate_totp_secret(num_bytes: int = 20) -> str:
    """Genera un secreto Base32 de 160 bits conforme a RFC 6238."""
    return base64.b32encode(secrets.token_bytes(num_bytes)).decode("ascii").rstrip("=")


def _normalize_b32(secret: str) -> bytes:
    cleaned = secret.strip().replace(" ", "").upper()
    pad = (-len(cleaned)) % 8
    return base64.b32decode(cleaned + ("=" * pad), casefold=True)


def get_totp_code(secret: str, for_time: int | None = None, step_seconds: int = 30, digits: int = 6) -> str:
    """Calcula el código TOTP de 6 dígitos para el timestamp dado."""
    ts = int(time.time() if for_time is None else for_time)
    counter = ts // step_seconds
    key = _normalize_b32(secret)
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code_int = (struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF) % (10**digits)
    return str(code_int).zfill(digits)


def verify_totp_code(
    secret: str,
    code: str,
    window: int = 1,
    for_time: int | None = None,
    step_seconds: int = 30,
) -> bool:
    """Valida un código TOTP con tolerancia de +/- `window` intervalos de 30s."""
    cleaned = str(code or "").strip().replace(" ", "")
    if not cleaned.isdigit() or len(cleaned) != 6:
        return False
    base_ts = int(time.time() if for_time is None else for_time)
    for offset in range(-window, window + 1):
        expected = get_totp_code(secret, for_time=base_ts + offset * step_seconds, step_seconds=step_seconds)
        if hmac.compare_digest(expected, cleaned):
            return True
    return False


def build_otpauth_uri(secret: str, username: str, issuer: str = "Prometheus PAP") -> str:
    label = quote(f"{issuer}:{username}")
    return f"otpauth://totp/{label}?secret={secret}&issuer={quote(issuer)}&algorithm=SHA1&digits=6&period=30"
