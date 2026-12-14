from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy.orm import Session

from backend.app.infrastructure.persistence.repositories.auth_repository import AuthRepository
from backend.app.models import Invitation, User


class AdminOperationError(ValueError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class AdminService:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._repository = AuthRepository(session)

    def create_invitation(self, *, email: str, admin_user_id: str) -> tuple[Invitation, str]:
        normalized = email.strip().lower()
        if self._repository.get_user_by_normalized_email(normalized) is not None:
            raise AdminOperationError("auth.email_already_registered")
        token = secrets.token_urlsafe(32)
        invitation = Invitation(
            id=str(uuid4()), email=email.strip(), normalized_email=normalized,
            token_hash=hashlib.sha256(token.encode("utf-8")).hexdigest(),
            created_by_user_id=admin_user_id,
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        )
        self._session.add(invitation)
        self._session.commit()
        return invitation, token

    def list_invitations(self) -> list[Invitation]:
        return self._repository.list_invitations()

    def revoke_invitation(self, invitation_id: str) -> None:
        invitation = self._repository.get_invitation_by_id_for_update(invitation_id)
        if invitation is None:
            raise AdminOperationError("auth.invitation_not_found")
        if invitation.consumed_at is not None:
            raise AdminOperationError("auth.invitation_already_used")
        if invitation.revoked_at is None:
            invitation.revoked_at = datetime.now(timezone.utc)
            self._session.commit()

    def list_users(self) -> list[User]:
        return self._repository.list_users()

    def set_user_status(self, *, user_id: str, status: str) -> User:
        user = self._repository.get_user_for_update(user_id)
        if user is None:
            raise AdminOperationError("auth.user_not_found")
        if user.role != "learner":
            raise AdminOperationError("auth.admin_status_protected")
        if user.status != status:
            user.status = status
            user.token_version += 1
            self._repository.revoke_all_user_sessions(
                user_id=user.id, reason="admin_status_changed", now=datetime.now(timezone.utc)
            )
            self._session.commit()
        return user
