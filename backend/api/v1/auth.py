from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.core.database import get_db
from backend.core.security import get_current_user
from backend.models.platform_models import PlatformUser
from backend.schemas.auth import ChangePasswordRequest, LoginRequest, TokenData, UserOut
from backend.schemas.common import ApiResponse
from backend.services.auth_service import authenticate_user, change_user_password, record_user_audit

router = APIRouter(prefix="/auth", tags=["Authentication (E01)"])


@router.post("/login", response_model=ApiResponse[TokenData])
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    """US-001: Autentica credenciales y retorna un JWT Bearer token."""
    token_data = authenticate_user(db, payload.username, payload.password)
    return ApiResponse(data=token_data, message="Login successful")


@router.post("/logout", response_model=ApiResponse[dict])
def logout(
    current_user: PlatformUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """US-003: Registra cierre de sesión auditado (stateless JWT)."""
    record_user_audit(db, current_user.username, "LOGOUT", "User logged out")
    return ApiResponse(data={"username": current_user.username}, message="Logout successful")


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

