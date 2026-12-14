from __future__ import annotations

import base64
import os
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session, sessionmaker

from backend.app.db import Base, get_session
from backend.app.infrastructure.secret_cipher import SecretCipher
from backend.app.models import EncryptedSecret, UserSecretReference
from tests.conftest import register_user


KEY = base64.urlsafe_b64encode(bytes(range(32))).decode('ascii')


@pytest.fixture
def store_sessions(session_factory):
    """Opt-in PostgreSQL tests use a disposable schema, never application rows."""
    database_url = os.getenv('SECRET_STORE_TEST_DATABASE_URL')
    if not database_url:
        yield session_factory
        return
    schema = 'secret_store_test_' + uuid4().hex
    control = create_engine(database_url)
    with control.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    engine = create_engine(
        database_url,
        connect_args={'options': f'-csearch_path={schema},public'},
        execution_options={'schema_translate_map': {None: schema}},
    )
    try:
        # Build only this feature's tables; unrelated legacy ORM defaults are
        # intentionally outside this integration test's schema contract.
        Base.metadata.create_all(engine, tables=[Base.metadata.tables[name] for name in (
            'users', 'auth_sessions', 'refresh_tokens', 'learner_profiles',
            'user_model_profiles', 'user_secret_references', 'encrypted_secrets',
        )])
        with engine.connect() as connection:
            assert connection.scalar(text('SELECT current_schema()')) == schema
        yield sessionmaker(bind=engine, expire_on_commit=False, class_=Session)
    finally:
        engine.dispose()
        with control.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        control.dispose()


def _store(sessions, key=KEY, version=1):
    from backend.app.infrastructure.secrets import PostgresEncryptedSecretStore
    return PostgresEncryptedSecretStore(sessions, SecretCipher(key), key_version=version)


def test_secret_survives_new_store_and_never_persists_plaintext(store_sessions):
    """An in-memory store, plaintext column, or missing commit breaks this test."""
    secret = 'opaque-provider-secret-with-spaces  '
    store = _store(store_sessions)
    store.put('model:a', secret)
    with store_sessions() as session:
        row = session.get(EncryptedSecret, 'model:a')
        assert row is not None
        first_ciphertext, first_nonce = row.ciphertext, row.nonce
        assert secret.encode() not in row.ciphertext
        assert len(row.nonce) == 12
        assert row.key_version == 1
    restarted = _store(store_sessions)
    assert restarted.get('model:a') == secret
    restarted.put('model:a', 'replacement')
    with store_sessions() as session:
        row = session.get(EncryptedSecret, 'model:a')
        assert row.ciphertext != first_ciphertext
        assert row.nonce != first_nonce
    assert _store(store_sessions).get('model:a') == 'replacement'
    restarted.delete('model:a')
    restarted.delete('model:a')
    with store_sessions() as session:
        assert session.get(EncryptedSecret, 'model:a') is None


@pytest.mark.parametrize('failure', ['wrong_key', 'tampered', 'aad', 'version', 'missing'])
def test_secret_reads_fail_closed_with_stable_error(store_sessions, failure):
    """Ignoring authentication/version or exposing crypto details breaks this test."""
    from backend.app.infrastructure.secrets import SecretStoreUnavailable
    store = _store(store_sessions)
    store.put('model:a', 'private-value')
    target = 'model:a'
    if failure == 'wrong_key':
        store = _store(store_sessions, base64.b64encode(b'x' * 32).decode())
    elif failure == 'version':
        store = _store(store_sessions, version=2)
    elif failure == 'missing':
        target = 'model:missing'
    else:
        with store_sessions() as session:
            row = session.get(EncryptedSecret, target)
            if failure == 'tampered':
                row.ciphertext = bytes([row.ciphertext[0] ^ 1]) + row.ciphertext[1:]
            else:
                session.add(EncryptedSecret(secret_ref='model:b', ciphertext=row.ciphertext, nonce=row.nonce, key_version=1))
                target = 'model:b'
            session.commit()
    with pytest.raises(SecretStoreUnavailable, match=r'^Secret store is unavailable\.$'):
        store.get(target)


@pytest.mark.parametrize('operation', ['put', 'get', 'delete'])
def test_database_failures_are_sanitized(operation):
    from backend.app.infrastructure.secrets import SecretStoreUnavailable
    def unavailable_session():
        raise RuntimeError('private database connection details')
    store = _store(unavailable_session)
    with pytest.raises(SecretStoreUnavailable, match=r'^Secret store is unavailable\.$'):
        getattr(store, operation)('ref', 'value') if operation == 'put' else getattr(store, operation)('ref')


@pytest.mark.parametrize('backend,key,version', [
    ('unknown', KEY, '1'), ('postgres_encrypted', '', '1'),
    ('postgres_encrypted', 'invalid', '1'),
    ('postgres_encrypted', base64.b64encode(b'short').decode(), '1'),
    ('postgres_encrypted', KEY, '0'), ('postgres_encrypted', KEY, 'invalid'),
])
def test_factory_rejects_invalid_configuration_without_reflecting_values(monkeypatch, store_sessions, backend, key, version):
    from backend.app.infrastructure.secrets import build_secret_store
    monkeypatch.setenv('SECRET_STORE_BACKEND', backend)
    monkeypatch.setenv('SECRET_STORE_MASTER_KEY', key)
    monkeypatch.setenv('SECRET_STORE_KEY_VERSION', version)
    with pytest.raises(ValueError) as exc:
        build_secret_store(session_factory=store_sessions)
    assert KEY not in str(exc.value)


def test_linux_factory_and_worker_share_persisted_store(monkeypatch, store_sessions):
    from backend.app.infrastructure import secrets
    from backend.app.routers import config
    from backend.app import worker
    monkeypatch.setattr(secrets.sys, 'platform', 'linux')
    monkeypatch.setenv('SECRET_STORE_BACKEND', 'postgres_encrypted')
    monkeypatch.setenv('SECRET_STORE_MASTER_KEY', KEY)
    monkeypatch.setenv('SECRET_STORE_KEY_VERSION', '1')
    monkeypatch.setattr('backend.app.db.SessionLocal', store_sessions)
    config.get_secret_store().put('worker:ref', 'shared-value')
    assert worker.get_secret_store().get('worker:ref') == 'shared-value'


def test_model_save_test_restart_and_isolation_with_real_encryption(client, store_sessions, monkeypatch):
    """The old Linux factory causes 503; bypassed ownership or persistence also fails."""
    from backend.app.main import app
    from backend.app.services.llm_gateway import LLMGatewayClient
    monkeypatch.setenv('SECRET_STORE_BACKEND', 'postgres_encrypted')
    monkeypatch.setenv('SECRET_STORE_MASTER_KEY', KEY)
    monkeypatch.setattr('backend.app.db.SessionLocal', store_sessions)
    def sessions():
        with store_sessions() as session:
            yield session
    app.dependency_overrides[get_session] = sessions
    original_init = LLMGatewayClient.__init__
    def provider(request):
        assert request.headers['authorization'] == 'Bearer test-provider-credential'
        return httpx.Response(200, json={'choices': [{'message': {'content': 'OK'}, 'finish_reason': 'stop'}]})
    def init(self, **kwargs):
        original_init(self, **kwargs, http_client=httpx.Client(transport=httpx.MockTransport(provider)))
    monkeypatch.setattr(LLMGatewayClient, '__init__', init)
    owner = register_user(client, email='encrypted-owner@example.com')
    other = register_user(client, email='encrypted-other@example.com')
    model = client.post('/api/config/models', headers=owner['headers'], json={
        'name': 'Encrypted model', 'capability': 'chat', 'base_url': 'https://api.deepseek.com',
        'model_name': 'deepseek-flash', 'provider': 'openai_compatible', 'enabled': True,
    }).json()
    path = '/api/config/models/' + model['id']
    saved = client.put(path + '/secret', headers=owner['headers'], json={'value': 'test-provider-credential'})
    assert saved.status_code == 200, saved.text
    assert saved.json() == {'configured': True, 'masked_value': '********'}
    assert client.put(path + '/secret', headers=other['headers'], json={'value': 'stolen'}).status_code == 404
    assert client.post(path + '/test', headers=other['headers']).status_code == 404
    result = client.post(path + '/test', headers=owner['headers'])
    assert result.json() == {'status': 'success', 'code': None}
    with store_sessions() as session:
        reference = session.scalar(select(UserSecretReference).where(UserSecretReference.owner_id == model['id']))
        assert _store(store_sessions).get(reference.secret_ref) == 'test-provider-credential'
    assert client.delete(path + '/secret', headers=owner['headers']).status_code == 204
    assert client.post(path + '/test', headers=owner['headers']).json() == {'status': 'failed', 'code': 'runtime.credential_missing'}
    with store_sessions() as session:
        assert session.scalar(select(EncryptedSecret)) is None
