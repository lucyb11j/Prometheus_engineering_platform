"""
Cifrado autenticado en reposo para credenciales de fuentes externas (ISO/IEC 27001 / NFR-003).
Usa Fernet (AES-CBC + HMAC-SHA256) derivado de CREDENTIAL_ENCRYPTION_KEY.
"""

import base64
import hashlib
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

from backend.core.config import settings

_ENC_PREFIX = "enc:v1:"
_SENSITIVE_KEYWORDS = ("password", "passwd", "secret", "token", "api_key", "apikey", "dsn", "connection_url", "private_key")


def _get_fernet() -> Fernet:
    raw_key = settings.CREDENTIAL_ENCRYPTION_KEY or settings.JWT_SECRET_KEY
    digest = hashlib.sha256(raw_key.encode("utf-8")).digest()
    fernet_key = base64.urlsafe_b64encode(digest)
    return Fernet(fernet_key)


def _is_sensitive_key(key: str) -> bool:
    lowered = key.lower()
    return any(tok in lowered for tok in _SENSITIVE_KEYWORDS)


def encrypt_value(plain: str) -> str:
    if not plain or plain.startswith(_ENC_PREFIX):
        return plain
    token = _get_fernet().encrypt(plain.encode("utf-8")).decode("ascii")
    return f"{_ENC_PREFIX}{token}"


def decrypt_value(value: str) -> str:
    if not isinstance(value, str) or not value.startswith(_ENC_PREFIX):
        return value
    ciphertext = value[len(_ENC_PREFIX):].encode("ascii")
    try:
        return _get_fernet().decrypt(ciphertext).decode("utf-8")
    except InvalidToken:
        # Evitar caídas silenciosas si se rotó la clave en dev; retorna tal cual para diagnóstico explícito
        return value


def encrypt_sensitive_config(config: dict[str, Any] | None) -> dict[str, Any]:
    """Cifra recursivamente los campos sensibles de connection_config antes de persistir en BD."""
    if not isinstance(config, dict):
        return {}
    out: dict[str, Any] = {}
    for k, v in config.items():
        if isinstance(v, dict):
            out[k] = encrypt_sensitive_config(v)
        elif isinstance(v, str) and _is_sensitive_key(k):
            out[k] = encrypt_value(v)
        else:
            out[k] = v
    return out


def decrypt_sensitive_config(config: dict[str, Any] | None) -> dict[str, Any]:
    """Descifra recursivamente los campos sensibles de connection_config solo para uso interno del conector."""
    if not isinstance(config, dict):
        return {}
    out: dict[str, Any] = {}
    for k, v in config.items():
        if isinstance(v, dict):
            out[k] = decrypt_sensitive_config(v)
        elif isinstance(v, str) and v.startswith(_ENC_PREFIX):
            out[k] = decrypt_value(v)
        else:
            out[k] = v
    return out
