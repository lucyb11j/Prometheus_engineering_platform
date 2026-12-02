from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from backend.core.database import get_db
from backend.core.security import require_roles
from backend.models.platform_models import PlatformUser, UserActivityAudit
from backend.schemas.auth import UserAuditOut, UserCreate, UserOut, UserUpdate
from backend.schemas.common import ApiResponse
from backend.services.auth_service import create_user, disable_user, list_users, update_user

router = APIRouter(prefix="/users", tags=["User Administration (E02)"])


@router.get("", response_model=ApiResponse[list[UserOut]])
def get_users(
    search: str | None = Query(default=None, description="Filtrar por username, email, nombre u organización"),
    organization: str | None = Query(default=None, description="Filtrar por organización (solo SuperAdmin)"),
    db: Session = Depends(get_db),
    current_user: PlatformUser = Depends(require_roles("SuperAdmin", "Admin")),
):
    """US-008: Lista usuarios con aislamiento por organización (SuperAdmin ve todo; Admin solo su org)."""
    users = [
        UserOut.model_validate(u)
        for u in list_users(db, search=search, actor_user=current_user, organization=organization)
    ]
    return ApiResponse(data=users, message=f"{len(users)} users found")


@router.post("", response_model=ApiResponse[UserOut], status_code=status.HTTP_201_CREATED)
def post_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    current_user: PlatformUser = Depends(require_roles("SuperAdmin", "Admin")),
):
    """US-004 / US-005: Crea un nuevo usuario respetando jerarquía SuperAdmin -> Admin -> Usuarios."""
    user = create_user(db, payload, actor=current_user.username, actor_user=current_user)
    return ApiResponse(data=UserOut.model_validate(user), message="User created")


@router.put("/{user_id}", response_model=ApiResponse[UserOut])
@router.patch("/{user_id}", response_model=ApiResponse[UserOut])
def put_user(
    user_id: int,
    payload: UserUpdate,
    db: Session = Depends(get_db),
    current_user: PlatformUser = Depends(require_roles("SuperAdmin", "Admin")),
):
    """US-006: Actualiza datos, rol, organización o alcance RLS de un usuario."""
    user = update_user(db, user_id, payload, actor=current_user.username, actor_user=current_user)
    return ApiResponse(data=UserOut.model_validate(user), message="User updated")


@router.delete("/{user_id}", response_model=ApiResponse[UserOut])
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: PlatformUser = Depends(require_roles("SuperAdmin", "Admin")),
):
    """US-007: Deshabilita lógicamente un usuario dentro de la jerarquía permitida."""
    user = disable_user(db, user_id, actor=current_user.username, actor_user=current_user)
    return ApiResponse(data=UserOut.model_validate(user), message="User disabled")


@router.get("/audit", response_model=ApiResponse[list[UserAuditOut]])
def get_user_audit(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles("SuperAdmin", "Admin")),
):
    """US-009: Consulta bitácora de auditoría de usuarios."""
    logs = (
        db.query(UserActivityAudit)
        .order_by(UserActivityAudit.created_at.desc())
        .limit(limit)
        .all()
    )
    return ApiResponse(
        data=[UserAuditOut.model_validate(row) for row in logs],
        message="User activity audit log",
    )

