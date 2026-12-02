from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from backend.core.config import settings
from backend.core.crypto import decrypt_value, encrypt_value
from backend.core.security import (
    create_access_token,
    create_refresh_token,
    decode_access_token,
    hash_password,
    is_token_revoked,
    revoke_token_payload,
    verify_password,
)
from backend.core.totp import build_otpauth_uri, generate_totp_secret, verify_totp_code
from backend.models.platform_models import PlatformUser, UserActivityAudit
from backend.schemas.auth import MfaSetupOut, TokenData, UserCreate, UserUpdate


def record_user_audit(db: Session, username: str, action: str, details: str | None = None) -> None:
    entry = UserActivityAudit(username=username, action=action, details=details)
    db.add(entry)
    db.commit()


def ensure_default_admin(db: Session) -> None:
    """Crea la cuenta raíz SuperAdmin y el Admin corporativo inicial de forma idempotente."""
    existing_super = db.query(PlatformUser).filter(PlatformUser.username == settings.DEFAULT_SUPERADMIN_USERNAME).first()
    if existing_super is None:
        superadmin = PlatformUser(
            username=settings.DEFAULT_SUPERADMIN_USERNAME,
            email=settings.DEFAULT_SUPERADMIN_EMAIL,
            full_name="Platform Super Administrator",
            role="SuperAdmin",
            organization="Platform Global",
            managed_by=None,
            password_hash=hash_password(settings.DEFAULT_SUPERADMIN_PASSWORD),
            is_active=True,
        )
        db.add(superadmin)
        db.commit()
        record_user_audit(db, superadmin.username, "BOOTSTRAP_SUPERADMIN", "Initial SuperAdmin account seeded")

    existing_admin = db.query(PlatformUser).filter(PlatformUser.username == settings.DEFAULT_ADMIN_USERNAME).first()
    if existing_admin is None:
        admin = PlatformUser(
            username=settings.DEFAULT_ADMIN_USERNAME,
            email=settings.DEFAULT_ADMIN_EMAIL,
            full_name="Corporate Admin — Prometheus",
            role="Admin",
            organization="Prometheus Corporate",
            managed_by=settings.DEFAULT_SUPERADMIN_USERNAME,
            password_hash=hash_password(settings.DEFAULT_ADMIN_PASSWORD),
            is_active=True,
        )
        db.add(admin)
        db.commit()
        record_user_audit(db, admin.username, "BOOTSTRAP_ADMIN", "Initial Admin account seeded")


def authenticate_user(
    db: Session,
    username: str,
    password: str,
    mfa_code: str | None = None,
) -> TokenData:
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
    if user.mfa_enabled:
        if not mfa_code:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="MFA code required",
            )
        plain_secret = decrypt_value(user.mfa_secret_enc or "")
        if not plain_secret or not verify_totp_code(plain_secret, mfa_code):
            record_user_audit(db, username, "MFA_FAILED", "Invalid TOTP code")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid MFA code",
            )

    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    record_user_audit(db, user.username, "LOGIN_SUCCESS", f"Role={user.role} MFA={user.mfa_enabled}")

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


def create_user(
    db: Session,
    payload: UserCreate,
    actor: str,
    actor_user: PlatformUser | None = None,
) -> PlatformUser:
    # Aislamiento jerárquico Multi-Admin:
    # Solo SuperAdmin puede crear SuperAdmin u otros Admin y asignar organizaciones distintas.
    if actor_user is not None and actor_user.role != "SuperAdmin":
        if payload.role in ("SuperAdmin", "Admin"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Solo SuperAdmin puede crear cuentas Admin o SuperAdmin",
            )
        target_org = actor_user.organization
        target_manager = actor_user.username
    else:
        target_org = payload.organization or ("Platform Global" if payload.role == "SuperAdmin" else "Prometheus Corporate")
        target_manager = payload.managed_by or actor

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
        organization=target_org,
        managed_by=target_manager,
        password_hash=hash_password(payload.password),
        allowed_projects=payload.allowed_projects,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    record_user_audit(
        db,
        actor,
        "USER_CREATED",
        f"Created user={user.username} role={user.role} org={user.organization} managed_by={user.managed_by}",
    )
    return user


def list_users(
    db: Session,
    search: str | None = None,
    actor_user: PlatformUser | None = None,
    organization: str | None = None,
) -> list[PlatformUser]:
    query = db.query(PlatformUser)
    if actor_user is not None and actor_user.role != "SuperAdmin":
        # Cada Admin solo ve los usuarios de su propia organización (excluyendo SuperAdmin)
        query = query.filter(
            PlatformUser.organization == actor_user.organization,
            PlatformUser.role != "SuperAdmin",
        )
    elif organization:
        query = query.filter(PlatformUser.organization == organization)

    if search:
        pattern = f"%{search}%"
        query = query.filter(
            or_(
                PlatformUser.username.ilike(pattern),
                PlatformUser.email.ilike(pattern),
                PlatformUser.full_name.ilike(pattern),
                PlatformUser.organization.ilike(pattern),
            )
        )
    return query.order_by(PlatformUser.user_id.asc()).all()


def update_user(
    db: Session,
    user_id: int,
    payload: UserUpdate,
    actor: str,
    actor_user: PlatformUser | None = None,
) -> PlatformUser:
    user = db.query(PlatformUser).filter(PlatformUser.user_id == user_id).first()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    if actor_user is not None and actor_user.role != "SuperAdmin":
        if user.role == "SuperAdmin" or user.organization != actor_user.organization:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No tienes permisos para modificar usuarios de otra organización o SuperAdmin",
            )
        if payload.role in ("SuperAdmin", "Admin"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Solo SuperAdmin puede asignar rol Admin o SuperAdmin",
            )

    if payload.email is not None:
        user.email = payload.email
    if payload.full_name is not None:
        user.full_name = payload.full_name
    if payload.role is not None:
        user.role = payload.role
    if payload.organization is not None and (actor_user is None or actor_user.role == "SuperAdmin"):
        user.organization = payload.organization
    if payload.managed_by is not None and (actor_user is None or actor_user.role == "SuperAdmin"):
        user.managed_by = payload.managed_by
    if payload.is_active is not None:
        user.is_active = payload.is_active
    if payload.password is not None:
        user.password_hash = hash_password(payload.password)
    if payload.allowed_projects is not None:
        user.allowed_projects = payload.allowed_projects

    db.commit()
    db.refresh(user)
    record_user_audit(db, actor, "USER_UPDATED", f"Updated user={user.username} role={user.role} org={user.organization}")
    return user


def disable_user(
    db: Session,
    user_id: int,
    actor: str,
    actor_user: PlatformUser | None = None,
) -> PlatformUser:
    user = db.query(PlatformUser).filter(PlatformUser.user_id == user_id).first()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if user.username == actor:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot disable your own active admin account",
        )
    if actor_user is not None and actor_user.role != "SuperAdmin":
        if user.role in ("SuperAdmin", "Admin") or user.organization != actor_user.organization:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Solo SuperAdmin puede deshabilitar cuentas Admin/SuperAdmin o de otra organización",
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


def setup_user_mfa(db: Session, user: PlatformUser) -> MfaSetupOut:
    """FR-001: Genera secreto TOTP cifrado con Fernet y URI otpauth:// para el usuario."""
    secret = generate_totp_secret()
    user.mfa_secret_enc = encrypt_value(secret)
    user.mfa_enabled = False
    db.commit()
    record_user_audit(db, user.username, "MFA_SETUP_INITIATED", "Generated TOTP secret")
    return MfaSetupOut(
        secret=secret,
        otpauth_uri=build_otpauth_uri(secret, user.username),
        mfa_enabled=False,
    )


def enable_user_mfa(db: Session, user: PlatformUser, code: str) -> None:
    """FR-001: Verifica el código TOTP de 6 dígitos y activa MFA en la cuenta."""
    if not user.mfa_secret_enc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="MFA setup not initiated",
        )
    plain_secret = decrypt_value(user.mfa_secret_enc)
    if not verify_totp_code(plain_secret, code):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid TOTP verification code",
        )
    user.mfa_enabled = True
    db.commit()
    record_user_audit(db, user.username, "MFA_ENABLED", "TOTP MFA verified and enabled")


def disable_user_mfa(db: Session, user: PlatformUser, code: str) -> None:
    """FR-001: Desactiva MFA tras validar un código TOTP vigente."""
    if not user.mfa_enabled or not user.mfa_secret_enc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="MFA is not enabled")
    plain_secret = decrypt_value(user.mfa_secret_enc)
    if not verify_totp_code(plain_secret, code):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid TOTP code")
    user.mfa_enabled = False
    user.mfa_secret_enc = None
    db.commit()
    record_user_audit(db, user.username, "MFA_DISABLED", "TOTP MFA disabled by user")

