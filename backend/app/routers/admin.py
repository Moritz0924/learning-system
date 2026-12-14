from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from backend.app.api.deps import require_role
from backend.app.api.schemas.admin import InvitationCreate, InvitationCreated, InvitationResponse, ManagedUserResponse, UserStatusUpdate
from backend.app.application.admin_service import AdminOperationError, AdminService
from backend.app.core.principal import Principal
from backend.app.core.security import auth_settings
from backend.app.db import get_session
from backend.app.infrastructure.auth.origin_validator import require_allowed_origin


router = APIRouter(prefix="/api/admin", tags=["admin"])


def _error(exc: AdminOperationError) -> HTTPException:
    http_status = status.HTTP_404_NOT_FOUND if exc.code in {"auth.invitation_not_found", "auth.user_not_found"} else status.HTTP_409_CONFLICT
    return HTTPException(status_code=http_status, detail={"code": exc.code})


@router.post("/invitations", response_model=InvitationCreated, status_code=status.HTTP_201_CREATED)
def create_invitation(payload: InvitationCreate, request: Request, principal: Principal = Depends(require_role("admin")), session: Session = Depends(get_session)):
    require_allowed_origin(request, auth_settings())
    try:
        invitation, token = AdminService(session).create_invitation(email=str(payload.email), admin_user_id=principal.user_id)
    except AdminOperationError as exc:
        raise _error(exc) from exc
    return {"id": invitation.id, "email": invitation.email, "created_at": invitation.created_at, "expires_at": invitation.expires_at, "consumed_at": invitation.consumed_at, "revoked_at": invitation.revoked_at, "token": token, "invite_url": f"/register#invite={token}"}


@router.get("/invitations", response_model=list[InvitationResponse])
def list_invitations(_principal: Principal = Depends(require_role("admin")), session: Session = Depends(get_session)):
    return AdminService(session).list_invitations()


@router.delete("/invitations/{invitation_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_invitation(invitation_id: str, request: Request, _principal: Principal = Depends(require_role("admin")), session: Session = Depends(get_session)) -> None:
    require_allowed_origin(request, auth_settings())
    try:
        AdminService(session).revoke_invitation(invitation_id)
    except AdminOperationError as exc:
        raise _error(exc) from exc


@router.get("/users", response_model=list[ManagedUserResponse])
def list_users(_principal: Principal = Depends(require_role("admin")), session: Session = Depends(get_session)):
    return AdminService(session).list_users()


@router.patch("/users/{user_id}/status", response_model=ManagedUserResponse)
def set_user_status(user_id: str, payload: UserStatusUpdate, request: Request, _principal: Principal = Depends(require_role("admin")), session: Session = Depends(get_session)):
    require_allowed_origin(request, auth_settings())
    try:
        return AdminService(session).set_user_status(user_id=user_id, status=payload.status)
    except AdminOperationError as exc:
        raise _error(exc) from exc
