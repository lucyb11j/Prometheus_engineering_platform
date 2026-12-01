from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from backend.core.config import settings
from backend.core.security import (
    create_access_token,
    create_refresh_token,
    decode_access_token,
    hash_password,
    is_token_revoked,
    revoke_token_payload,
    verify_password,
)
from backend.models.platform_models import PlatformUser, UserActivityAudit
from backend.schemas.auth import TokenData, UserCreate, UserUpdate


def record_user_audit(db: Session, username: str, action: str, details: str | None = None) -> None:
    entry = UserActivityAudit(username=username, action=action, details=details)
    db.add(entry)
    db.commit()


def ensure_default_admin(db: Session) -> None:
    """Crea el usuario Admin inicial si la tabla de usuarios está vacía."""
    existing = db.query(PlatformUser).first()
    if existing is not None:
        return
    admin = PlatformUser(
        username=settings.DEFAULT_ADMIN_USERNAME,
        email=settings.DEFAULT_ADMIN_EMAIL,
        full_name="Platform Administrator",
        role="Admin",
        password_hash=hash_password(settings.DEFAULT_ADMIN_PASSWORD),
        is_active=True,
    )
    db.add(admin)
    db.commit()
    record_user_audit(db, admin.username, "BOOTSTRAP_ADMIN", "Initial admin account seeded")


def authenticate_user(db: Session, username: str, password: str) -> TokenData:
    user = db.query(PlatformUser).filter(PlatformUser.username == username).first()
    if user is None or not verify_password(password, user.password_hash):
        record_user_audit(db, username, "LOGIN_FAILED", "Invalid credentials")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )
    if not user.is_active:
        record_user_audit(db, username, "LOGIN_BLOCKED", "Disabled user attempted login")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled",
        )

    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    record_user_audit(db, user.username, "LOGIN_SUCCESS", f"Role={user.role}")

    token = create_access_token(subject=user.username, role=user.role, user_id=user.user_id)
    refresh = create_refresh_token(subject=user.username, role=user.role, user_id=user.user_id)
    return TokenData(
        access_token=token,
        refresh_token=refresh,
        expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        role=user.role,  # type: ignore[arg-type]
        username=user.username,
    )


def refresh_user_tokens(db: Session, raw_refresh_token: str) -> TokenData:
    """Valida refresh token, verifica no-revocación, lo rota y emite nuevo par de tokens."""
    payload = decode_access_token(raw_refresh_token, expected_type="refresh")
    if is_token_revoked(db, payload.get("jti")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has been revoked",
        )

    username = payload.get("sub")
    user = db.query(PlatformUser).filter(PlatformUser.username == username).first()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or disabled",
        )

    # Rotación de refresh token: invalidar el anterior antes de emitir el nuevo
    revoke_token_payload(db, payload)
    new_access = create_access_token(subject=user.username, role=user.role, user_id=user.user_id)
    new_refresh = create_refresh_token(subject=user.username, role=user.role, user_id=user.user_id)
    record_user_audit(db, user.username, "TOKEN_REFRESHED", "Access and refresh tokens rotated")

    return TokenData(
        access_token=new_access,
        refresh_token=new_refresh,
        expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        role=user.role,  # type: ignore[arg-type]
        username=user.username,
    )


def revoke_user_session(
    db: Session,
    username: str,
    access_token: str | None = None,
    refresh_token: str | None = None,
) -> None:
    """Revoca efectivamente tanto el access_token como el refresh_token en app.revoked_tokens."""
    if access_token:
        try:
            revoke_token_payload(db, decode_access_token(access_token, expected_type="access"))
        except HTTPException:
            pass
    if refresh_token:
        try:
            revoke_token_payload(db, decode_access_token(refresh_token, expected_type="refresh"))
        except HTTPException:
            pass
    record_user_audit(db, username, "LOGOUT", "User logged out and tokens revoked")


def create_user(db: Session, payload: UserCreate, actor: str) -> PlatformUser:
    conflict = (
        db.query(PlatformUser)
        .filter(or_(PlatformUser.username == payload.username, PlatformUser.email == payload.email))
        .first()
    )
    if conflict is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username or email already registered",
        )

    user = PlatformUser(
        username=payload.username,
        email=payload.email,
        full_name=payload.full_name,
        role=payload.role,
        password_hash=hash_password(payload.password),
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    record_user_audit(db, actor, "USER_CREATED", f"Created user={user.username} role={user.role}")
    return user


def list_users(db: Session, search: str | None = None) -> list[PlatformUser]:
    query = db.query(PlatformUser)
    if search:
        pattern = f"%{search}%"
        query = query.filter(
            or_(
                PlatformUser.username.ilike(pattern),
                PlatformUser.email.ilike(pattern),
                PlatformUser.full_name.ilike(pattern),
            )
        )
    return query.order_by(PlatformUser.user_id.asc()).all()


def update_user(db: Session, user_id: int, payload: UserUpdate, actor: str) -> PlatformUser:
    user = db.query(PlatformUser).filter(PlatformUser.user_id == user_id).first()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    if payload.email is not None:
        user.email = payload.email
    if payload.full_name is not None:
        user.full_name = payload.full_name
    if payload.role is not None:
        user.role = payload.role
    if payload.is_active is not None:
        user.is_active = payload.is_active
    if payload.password is not None:
        user.password_hash = hash_password(payload.password)

    db.commit()
    db.refresh(user)
    record_user_audit(db, actor, "USER_UPDATED", f"Updated user={user.username}")
    return user


def disable_user(db: Session, user_id: int, actor: str) -> PlatformUser:
    user = db.query(PlatformUser).filter(PlatformUser.user_id == user_id).first()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if user.username == actor:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot disable your own active admin account",
        )
    user.is_active = False
    db.commit()
    db.refresh(user)
    record_user_audit(db, actor, "USER_DISABLED", f"Disabled user={user.username}")
    return user


def change_user_password(
    db: Session,
    user: PlatformUser,
    current_password: str,
    new_password: str,
) -> None:
    if not verify_password(current_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )
    user.password_hash = hash_password(new_password)
    db.commit()
    record_user_audit(db, user.username, "PASSWORD_CHANGED", "User updated own password")

