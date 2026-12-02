from datetime import datetime, timedelta, timezone
from typing import Any, Callable
import uuid

import bcrypt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy.orm import Session

from backend.core.config import settings
from backend.core.database import get_db

VALID_ROLES = ("Admin", "Executive", "Director", "Analyst", "Engineer")

bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(plain_password: str) -> str:
    """Genera un hash bcrypt seguro para almacenamiento de contraseñas."""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Valida una contraseña en texto plano contra su hash bcrypt."""
    return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))


def create_access_token(
    subject: str,
    role: str,
    user_id: int,
    expires_delta: timedelta | None = None,
) -> str:
    """Genera un JWT Access Token firmado con HS256 e identificador único jti."""
    now = datetime.now(timezone.utc)
    expire = now + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    payload: dict[str, Any] = {
        "sub": subject,
        "role": role,
        "uid": user_id,
        "type": "access",
        "jti": str(uuid.uuid4()),
        "exp": expire,
        "iat": now,
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(
    subject: str,
    role: str,
    user_id: int,
    expires_delta: timedelta | None = None,
) -> str:
    """Genera un JWT Refresh Token de mayor duración con jti para rotación y revocación."""
    now = datetime.now(timezone.utc)
    expire = now + (expires_delta or timedelta(minutes=settings.REFRESH_TOKEN_EXPIRE_MINUTES))
    payload: dict[str, Any] = {
        "sub": subject,
        "role": role,
        "uid": user_id,
        "type": "refresh",
        "jti": str(uuid.uuid4()),
        "exp": expire,
        "iat": now,
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str, expected_type: str = "access") -> dict[str, Any]:
    """Decodifica y valida un JWT Bearer token verificando firma, expiración y tipo."""
    try:
        payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token expired",
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token",
        ) from exc

    tok_type = payload.get("type", "access")
    if expected_type and tok_type != expected_type:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token type: expected {expected_type}",
        )
    return payload


def is_token_revoked(db: Session, jti: str | None) -> bool:
    if not jti:
        return False
    from backend.models.platform_models import RevokedToken

    return db.query(RevokedToken).filter(RevokedToken.jti == jti).first() is not None


def revoke_token_payload(db: Session, payload: dict[str, Any]) -> None:
    """Persiste el jti del token en app.revoked_tokens para invalidarlo de inmediato."""
    from backend.models.platform_models import RevokedToken

    jti = payload.get("jti")
    if not jti:
        return
    if db.query(RevokedToken).filter(RevokedToken.jti == jti).first() is not None:
        return

    exp_raw = payload.get("exp")
    if isinstance(exp_raw, (int, float)):
        expires_at = datetime.fromtimestamp(exp_raw, tz=timezone.utc)
    elif isinstance(exp_raw, datetime):
        expires_at = exp_raw
    else:
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    db.add(
        RevokedToken(
            jti=str(jti),
            username=str(payload.get("sub") or "unknown"),
            token_type=str(payload.get("type") or "access"),
            expires_at=expires_at,
        )
    )
    db.commit()


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
):
    """Obtiene el usuario autenticado vigente validando firma, revocación y estado activo."""
    from backend.models.platform_models import PlatformUser

    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Bearer token",
        )

    payload = decode_access_token(credentials.credentials, expected_type="access")
    if is_token_revoked(db, payload.get("jti")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has been revoked",
        )

    username = payload.get("sub")
    if not username:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token subject",
        )

    user = db.query(PlatformUser).filter(PlatformUser.username == username).first()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or disabled",
        )
    return user


def require_roles(*allowed_roles: str) -> Callable:
    """Dependencia RBAC jerárquica: SuperAdmin hereda acceso total a todos los módulos."""

    def _role_checker(current_user=Depends(get_current_user)):
        if current_user.role == "SuperAdmin":
            return current_user
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions. Required roles: {', '.join(allowed_roles)}",
            )
        return current_user

    return _role_checker


def get_allowed_projects(user) -> list[str] | None:
    """
    FR-002 (Row-Level Security): Retorna lista de project_id asignados al usuario.
    Retorna None si el usuario tiene visibilidad global (SuperAdmin, Admin o sin restricción).
    """
    if user is None or getattr(user, "role", None) in ("SuperAdmin", "Admin"):
        return None
    assigned = getattr(user, "allowed_projects", None)
    if not assigned:
        return None
    return [str(pid) for pid in assigned if pid]


def assert_project_access(user, project_id: str) -> None:
    """Bloquea con 403 el acceso a un proyecto fuera del alcance RLS del usuario."""
    allowed = get_allowed_projects(user)
    if allowed is not None and project_id not in allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Row-Level Security: no access to project '{project_id}'",
        )

