from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest


@pytest.mark.skipif(shutil.which("pwsh") is None, reason="PowerShell is unavailable")
def test_local_env_loader_imports_persisted_jwt_secret_and_preserves_shell_override(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text("JWT_SECRET_KEY=stored-secret-key-with-more-than-32-characters\nDATABASE_URL='postgresql+psycopg://example'\n", encoding="utf-8")
    loader = Path(__file__).resolve().parents[2] / "scripts" / "load-env.ps1"
    quoted_loader = str(loader).replace("'", "''")
    quoted_env = str(env_file).replace("'", "''")
    command = (
        f". '{quoted_loader}' -Path '{quoted_env}'; "
        "Write-Output ($env:JWT_SECRET_KEY -eq 'stored-secret-key-with-more-than-32-characters'); "
        "Write-Output ($env:DATABASE_URL -eq 'postgresql+psycopg://example')"
    )
    environment = os.environ.copy()
    environment.pop("JWT_SECRET_KEY", None)
    environment.pop("DATABASE_URL", None)
    result = subprocess.run([shutil.which("pwsh"), "-NoProfile", "-Command", command], env=environment, text=True, capture_output=True)
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == ["True", "True"]

    environment["JWT_SECRET_KEY"] = "shell-value"
    result = subprocess.run([shutil.which("pwsh"), "-NoProfile", "-Command", command], env=environment, text=True, capture_output=True)
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == ["False", "True"]


@pytest.mark.skipif(shutil.which("pwsh") is None, reason="PowerShell is unavailable")
def test_dev_launcher_stops_before_api_when_migration_fails():
    root = Path(__file__).resolve().parents[2]
    environment = os.environ.copy()
    environment["JWT_SECRET_KEY"] = "test-secret-key-that-is-long-enough-for-hs256"
    environment["DATABASE_URL"] = "not-a-database-url"
    result = subprocess.run(
        [shutil.which("pwsh"), "-NoProfile", "-File", str(root / "scripts" / "dev-backend.ps1")],
        cwd=root, env=environment, text=True, capture_output=True, timeout=30,
    )
    assert result.returncode != 0
    assert "Database migration failed; API was not started." in result.stderr
