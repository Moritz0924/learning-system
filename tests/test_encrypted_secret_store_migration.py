from __future__ import annotations

from datetime import datetime, timezone

import pytest
from alembic.command import downgrade, upgrade
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text


def test_encrypted_secret_store_migration_round_trips(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    database_url = f"sqlite+pysqlite:///{tmp_path / 'encrypted-secrets-round-trip.db'}"
    config = Config("backend/alembic.ini")
    config.set_main_option("script_location", "backend/alembic")
    config.set_main_option("sqlalchemy.url", database_url)
    upgrade(config, "20260831_0027")

    engine = create_engine(database_url)
    assert "encrypted_secrets" not in inspect(engine).get_table_names()
    upgrade(config, "20261006_0028")
    schema = inspect(engine)
    columns = {column["name"]: column for column in schema.get_columns("encrypted_secrets")}
    assert set(columns) == {
        "secret_ref", "ciphertext", "nonce", "key_version", "created_at", "updated_at"
    }
    assert all(not column["nullable"] for column in columns.values())
    assert schema.get_pk_constraint("encrypted_secrets")["constrained_columns"] == ["secret_ref"]

    downgrade(config, "-1")
    assert "encrypted_secrets" not in inspect(engine).get_table_names()
    upgrade(config, "20261006_0028")
    assert "encrypted_secrets" in inspect(engine).get_table_names()
    engine.dispose()


def test_downgrade_refuses_nonempty_encrypted_secrets(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    database_url = f"sqlite+pysqlite:///{tmp_path / 'encrypted-secrets.db'}"
    config = Config("backend/alembic.ini")
    config.set_main_option("script_location", "backend/alembic")
    config.set_main_option("sqlalchemy.url", database_url)
    upgrade(config, "20261006_0028")

    engine = create_engine(database_url)
    now = datetime.now(timezone.utc)
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO encrypted_secrets "
                "(secret_ref, ciphertext, nonce, created_at, updated_at) "
                "VALUES (:secret_ref, :ciphertext, :nonce, :created_at, :updated_at)"
            ),
            {
                "secret_ref": "test-ref",
                "ciphertext": b"ciphertext",
                "nonce": b"twelve-bytes",
                "created_at": now,
                "updated_at": now,
            },
        )

    with pytest.raises(RuntimeError, match="encrypted_secrets.*contains data"):
        downgrade(config, "-1")

    assert "encrypted_secrets" in inspect(engine).get_table_names()
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT COUNT(*) FROM encrypted_secrets")) == 1
        assert connection.scalar(text("SELECT key_version FROM encrypted_secrets")) == 1
        assert connection.scalar(text("SELECT version_num FROM alembic_version")) == "20261006_0028"
    engine.dispose()
