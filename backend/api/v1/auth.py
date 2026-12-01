from fastapi import APIRouter, Body, Cookie, Depends, HTTPException, Response, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from backend.core.config import settings
from backend.core.database import get_db
from backend.core.security import bearer_scheme, get_current_user
from backend.models.platform_models import PlatformUser
from backend.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    MfaCodeRequest,
    MfaSetupOut,
    RefreshTokenRequest,
    TokenData,
    UserOut,
)
from backend.schemas.common import ApiResponse
from backend.services.auth_service import (
    authenticate_user,
    change_user_password,
    disable_user_mfa,
    enable_user_mfa,
    refresh_user_tokens,
    revoke_user_session,
    setup_user_mfa,
)

router = APIRouter(prefix="/auth", tags=["Authentication (E01)"])

_REFRESH_COOKIE_NAME = "pap_refresh_token"


def _set_refresh_cookie(response: Response, refresh_token: str | None) -> None:
    if not refresh_token:
        return
    response.set_cookie(
        key=_REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_MINUTES * 60,
        path="/api/v1/auth",
    )


@router.post("/login", response_model=ApiResponse[TokenData])
def login(payload: LoginRequest, response: Response, db: Session = Depends(get_db)):
    """US-001 / FR-001: Autentica credenciales (+ TOTP MFA opcional), emite JWT + Refresh Token y cookie HttpOnly."""
    token_data = authenticate_user(db, payload.username, payload.password, mfa_code=payload.mfa_code)
    _set_refresh_cookie(response, token_data.refresh_token)
    return ApiResponse(data=token_data, message="Login successful")


@router.post("/refresh", response_model=ApiResponse[TokenData])
def refresh_token(
    response: Response,
    payload: RefreshTokenRequest | None = Body(default=None),
    pap_refresh_token: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
):
    """Rota el Refresh Token (desde cookie HttpOnly o body) y emite un nuevo Access Token."""
    raw_refresh = (payload.refresh_token if payload else None) or pap_refresh_token
    if not raw_refresh:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing refresh token",
        )
    token_data = refresh_user_tokens(db, raw_refresh)
    _set_refresh_cookie(response, token_data.refresh_token)
    return ApiResponse(data=token_data, message="Token refreshed")


@router.post("/logout", response_model=ApiResponse[dict])
def logout(
    response: Response,
    payload: RefreshTokenRequest | None = Body(default=None),
    pap_refresh_token: str | None = Cookie(default=None),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    current_user: PlatformUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """US-003: Revoca el Access Token y Refresh Token en BD y limpia la cookie HttpOnly."""
    access_tok = credentials.credentials if credentials else None
    refresh_tok = (payload.refresh_token if payload else None) or pap_refresh_token
    revoke_user_session(db, current_user.username, access_token=access_tok, refresh_token=refresh_tok)
    response.delete_cookie(key=_REFRESH_COOKIE_NAME, path="/api/v1/auth")
    return ApiResponse(data={"username": current_user.username, "revoked": True}, message="Logout successful")


@router.get("/me", response_model=ApiResponse[UserOut])
def me(current_user: PlatformUser = Depends(get_current_user)):
    """Retorna el perfil y rol del usuario autenticado."""
    return ApiResponse(data=UserOut.model_validate(current_user), message="Authenticated user profile")


@router.post("/change-password", response_model=ApiResponse[dict])
def change_password(
    payload: ChangePasswordRequest,
    current_user: PlatformUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """US-002: Permite al usuario autenticado actualizar su contraseña."""
    change_user_password(db, current_user, payload.current_password, payload.new_password)
    return ApiResponse(data={"username": current_user.username}, message="Password updated")


@router.post("/mfa/setup", response_model=ApiResponse[MfaSetupOut])
def mfa_setup(
    current_user: PlatformUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """FR-001: Inicia configuración TOTP MFA generando secreto cifrado y URI otpauth://."""
    res = setup_user_mfa(db, current_user)
    return ApiResponse(data=res, message="MFA TOTP setup initialized")


@router.post("/mfa/verify", response_model=ApiResponse[dict])
def mfa_verify(
    payload: MfaCodeRequest,
    current_user: PlatformUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """FR-001: Valida código TOTP de 6 dígitos y activa MFA en la cuenta."""
    enable_user_mfa(db, current_user, payload.code)
    return ApiResponse(data={"username": current_user.username, "mfa_enabled": True}, message="MFA enabled")


@router.post("/mfa/disable", response_model=ApiResponse[dict])
def mfa_disable(
    payload: MfaCodeRequest,
    current_user: PlatformUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """FR-001: Desactiva MFA tras validar un código TOTP vigente."""
    disable_user_mfa(db, current_user, payload.code)
    return ApiResponse(data={"username": current_user.username, "mfa_enabled": False}, message="MFA disabled")

