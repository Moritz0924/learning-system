from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from backend.app.application.auth_service import AuthError, EmailAlreadyRegistered
from backend.app.application.auth_service import AuthService
from backend.app.core.security import auth_configuration_errors, auth_settings
from sqlalchemy import text

from backend.app.models import User
from backend.app.main import app


def _admin_token(client, db_session) -> str:
    AuthService(db_session, auth_settings()).bootstrap_admin(
        email="owner@example.com", password="correct horse battery staple", display_name="Owner"
    )
    response = client.post("/api/auth/login", json={"email": "owner@example.com", "password": "correct horse battery staple"})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def test_missing_jwt_secret_is_rejected_in_development(monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    assert "JWT_SECRET_KEY must contain at least 32 bytes" in auth_configuration_errors()


def test_api_startup_fails_before_serving_with_missing_jwt_secret(monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY must contain at least 32 bytes"):
        with TestClient(app):
            pass


def test_public_registration_is_closed_by_default(client, monkeypatch):
    monkeypatch.delenv("AUTH_PUBLIC_REGISTRATION_ENABLED", raising=False)
    response = client.post("/api/auth/register", json={"email": "closed@example.com", "password": "correct horse battery staple", "display_name": "Closed"})
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "auth.registration_closed"
    policy = client.get("/api/auth/registration-policy")
    assert policy.json() == {"public_registration_enabled": False}


def test_admin_can_invite_once_and_learner_cannot(client, db_session, monkeypatch):
    monkeypatch.delenv("AUTH_PUBLIC_REGISTRATION_ENABLED", raising=False)
    admin_token = _admin_token(client, db_session)
    created = client.post("/api/admin/invitations", headers={"Authorization": f"Bearer {admin_token}"}, json={"email": "Invitee@Example.com"})
    assert created.status_code == 201, created.text
    invite = created.json()
    assert invite["invite_url"].startswith("/register#invite=")
    stored = db_session.execute(text("SELECT token_hash FROM invitations WHERE id = :id"), {"id": invite["id"]}).scalar_one()
    assert invite["token"] not in stored

    registered = client.post("/api/auth/register", json={"email": "invitee@example.com", "password": "correct horse battery staple", "display_name": "Invitee", "invite_token": invite["token"]})
    assert registered.status_code == 201, registered.text
    assert registered.json()["user"]["role"] == "learner"
    replay = client.post("/api/auth/register", json={"email": "invitee@example.com", "password": "correct horse battery staple", "display_name": "Other", "invite_token": invite["token"]})
    assert replay.status_code == 403
    learner_token = registered.json()["access_token"]
    denied = client.post("/api/admin/invitations", headers={"Authorization": f"Bearer {learner_token}"}, json={"email": "new@example.com"})
    assert denied.status_code == 403


def test_invitation_is_email_bound_and_expires(client, db_session, monkeypatch):
    monkeypatch.delenv("AUTH_PUBLIC_REGISTRATION_ENABLED", raising=False)
    admin_token = _admin_token(client, db_session)
    created = client.post("/api/admin/invitations", headers={"Authorization": f"Bearer {admin_token}"}, json={"email": "target@example.com"}).json()
    wrong = client.post("/api/auth/register", json={"email": "wrong@example.com", "password": "correct horse battery staple", "display_name": "Wrong", "invite_token": created["token"]})
    assert wrong.status_code == 403
    db_session.execute(text("UPDATE invitations SET expires_at = :expires_at WHERE id = :id"), {"expires_at": datetime.now(timezone.utc) - timedelta(seconds=1), "id": created["id"]})
    db_session.commit()
    expired = client.post("/api/auth/register", json={"email": "target@example.com", "password": "correct horse battery staple", "display_name": "Target", "invite_token": created["token"]})
    assert expired.status_code == 403


def test_disabling_user_revokes_existing_access_and_refresh(client, db_session, monkeypatch):
    monkeypatch.setenv("AUTH_PUBLIC_REGISTRATION_ENABLED", "true")
    admin_token = _admin_token(client, db_session)
    registered = client.post("/api/auth/register", json={"email": "learner@example.com", "password": "correct horse battery staple", "display_name": "Learner"})
    assert registered.status_code == 201
    user_id = registered.json()["user"]["id"]
    learner_token = registered.json()["access_token"]
    changed = client.patch(f"/api/admin/users/{user_id}/status", headers={"Authorization": f"Bearer {admin_token}"}, json={"status": "disabled"})
    assert changed.status_code == 200, changed.text
    assert changed.json()["status"] == "disabled"
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {learner_token}"}).status_code == 401
    assert client.post("/api/auth/refresh").status_code == 401
    assert db_session.get(User, user_id).status == "disabled"


def test_bootstrap_is_idempotent(db_session):
    service = AuthService(db_session, auth_settings())
    first = service.bootstrap_admin(email="admin@example.com", password="correct horse battery staple", display_name="Admin")
    again = service.bootstrap_admin(email="ADMIN@example.com", password="correct horse battery staple", display_name="Admin")
    assert first.id == again.id
    assert first.role == "admin"


def test_bootstrap_does_not_promote_existing_learner(db_session):
    service = AuthService(db_session, auth_settings())
    learner = User(id="existing-learner", email="learner@example.com", normalized_email="learner@example.com", display_name="Learner", role="learner")
    db_session.add(learner)
    db_session.commit()
    with pytest.raises(EmailAlreadyRegistered):
        service.bootstrap_admin(email="learner@example.com", password="correct horse battery staple", display_name="Admin")
    assert db_session.get(User, learner.id).role == "learner"


def test_bootstrap_rejects_email_that_cannot_log_in(db_session):
    with pytest.raises(AuthError, match="valid email"):
        AuthService(db_session, auth_settings()).bootstrap_admin(
            email="not-an-email", password="correct horse battery staple", display_name="Admin"
        )


def test_admin_can_revoke_invitation_and_cannot_disable_admin(client, db_session, monkeypatch):
    monkeypatch.delenv("AUTH_PUBLIC_REGISTRATION_ENABLED", raising=False)
    admin_token = _admin_token(client, db_session)
    headers = {"Authorization": f"Bearer {admin_token}"}
    created = client.post("/api/admin/invitations", headers=headers, json={"email": "revoked@example.com"}).json()
    listed = client.get("/api/admin/invitations", headers=headers)
    assert listed.status_code == 200
    assert created["token"] not in listed.text
    assert client.delete(f"/api/admin/invitations/{created['id']}", headers=headers).status_code == 204
    denied = client.post("/api/auth/register", json={"email": "revoked@example.com", "password": "correct horse battery staple", "display_name": "Revoked", "invite_token": created["token"]})
    assert denied.status_code == 403
    admin_id = client.get("/api/auth/me", headers=headers).json()["id"]
    protected = client.patch(f"/api/admin/users/{admin_id}/status", headers=headers, json={"status": "disabled"})
    assert protected.status_code == 409
    assert db_session.get(User, admin_id).status == "active"
