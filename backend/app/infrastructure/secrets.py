from __future__ import annotations

import ctypes
import os
import sys
from collections.abc import Callable
from ctypes import wintypes
from typing import Protocol

from sqlalchemy.orm import Session

from backend.app.infrastructure.secret_cipher import EncryptedPayload, SecretCipher
from backend.app.models import EncryptedSecret


class SecretStore(Protocol):
    def put(self, secret_ref: str, value: str) -> None: ...

    def get(self, secret_ref: str) -> str: ...

    def delete(self, secret_ref: str) -> None: ...


class SecretStoreUnavailable(RuntimeError):
    """Raised when the operating-system secret store cannot be used."""

    def __init__(self) -> None:
        super().__init__("Secret store is unavailable.")


class WindowsCredentialManagerSecretStore:
    """Credential Manager-backed store for user configuration secrets."""

    _CRED_TYPE_GENERIC = 1
    _CRED_PERSIST_LOCAL_MACHINE = 2

    def __init__(self) -> None:
        if sys.platform != "win32":
            raise SecretStoreUnavailable()
        try:
            self._advapi32 = ctypes.WinDLL("Advapi32.dll", use_last_error=True)
        except (AttributeError, OSError) as exc:
            raise SecretStoreUnavailable() from exc
        self._credential_type = self._make_credential_type()
        self._advapi32.CredWriteW.argtypes = [ctypes.POINTER(self._credential_type), wintypes.DWORD]
        self._advapi32.CredWriteW.restype = wintypes.BOOL
        self._advapi32.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(ctypes.POINTER(self._credential_type))]
        self._advapi32.CredReadW.restype = wintypes.BOOL
        self._advapi32.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
        self._advapi32.CredDeleteW.restype = wintypes.BOOL
        self._advapi32.CredFree.argtypes = [ctypes.c_void_p]
        self._advapi32.CredFree.restype = None

    @staticmethod
    def _make_credential_type():
        class FILETIME(ctypes.Structure):
            _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]

        class CREDENTIALW(ctypes.Structure):
            _fields_ = [
                ("Flags", wintypes.DWORD),
                ("Type", wintypes.DWORD),
                ("TargetName", wintypes.LPWSTR),
                ("Comment", wintypes.LPWSTR),
                ("LastWritten", FILETIME),
                ("CredentialBlobSize", wintypes.DWORD),
                ("CredentialBlob", ctypes.POINTER(ctypes.c_byte)),
                ("Persist", wintypes.DWORD),
                ("AttributeCount", wintypes.DWORD),
                ("Attributes", ctypes.c_void_p),
                ("TargetAlias", wintypes.LPWSTR),
                ("UserName", wintypes.LPWSTR),
            ]

        return CREDENTIALW

    def put(self, secret_ref: str, value: str) -> None:
        encoded = value.encode("utf-16-le")
        blob = (ctypes.c_byte * len(encoded)).from_buffer_copy(encoded)
        credential = self._credential_type(
            Type=self._CRED_TYPE_GENERIC,
            TargetName=secret_ref,
            CredentialBlobSize=len(encoded),
            CredentialBlob=ctypes.cast(blob, ctypes.POINTER(ctypes.c_byte)),
            Persist=self._CRED_PERSIST_LOCAL_MACHINE,
            UserName="learning-system",
        )
        if not self._advapi32.CredWriteW(ctypes.byref(credential), 0):
            raise SecretStoreUnavailable()

    def get(self, secret_ref: str) -> str:
        credential_pointer = ctypes.POINTER(self._credential_type)()
        if not self._advapi32.CredReadW(secret_ref, self._CRED_TYPE_GENERIC, 0, ctypes.byref(credential_pointer)):
            raise SecretStoreUnavailable()
        try:
            credential = credential_pointer.contents
            if credential.CredentialBlobSize % 2:
                raise SecretStoreUnavailable()
            return ctypes.string_at(credential.CredentialBlob, credential.CredentialBlobSize).decode("utf-16-le")
        finally:
            self._advapi32.CredFree(credential_pointer)

    def delete(self, secret_ref: str) -> None:
        if not self._advapi32.CredDeleteW(secret_ref, self._CRED_TYPE_GENERIC, 0):
            raise SecretStoreUnavailable()


class PostgresEncryptedSecretStore:
    """Encrypted durable storage; each operation owns a short database session."""

    def __init__(
        self,
        session_factory: Callable[[], Session],
        cipher: SecretCipher,
        *,
        key_version: int = 1,
    ) -> None:
        if key_version < 1:
            raise ValueError("SECRET_STORE_KEY_VERSION must be a positive integer")
        self._session_factory = session_factory
        self._cipher = cipher
        self._key_version = key_version

    def put(self, secret_ref: str, value: str) -> None:
        try:
            payload = self._cipher.encrypt(secret_ref, value)
            with self._session_factory() as session:
                row = session.get(EncryptedSecret, secret_ref)
                if row is None:
                    row = EncryptedSecret(secret_ref=secret_ref)
                    session.add(row)
                row.ciphertext = payload.ciphertext
                row.nonce = payload.nonce
                row.key_version = self._key_version
                session.commit()
        except Exception:
            raise SecretStoreUnavailable() from None

    def get(self, secret_ref: str) -> str:
        try:
            with self._session_factory() as session:
                row = session.get(EncryptedSecret, secret_ref)
                if row is None or row.key_version != self._key_version:
                    raise SecretStoreUnavailable()
                return self._cipher.decrypt(
                    secret_ref,
                    EncryptedPayload(ciphertext=row.ciphertext, nonce=row.nonce),
                )
        except Exception:
            raise SecretStoreUnavailable() from None

    def delete(self, secret_ref: str) -> None:
        try:
            with self._session_factory() as session:
                row = session.get(EncryptedSecret, secret_ref)
                if row is not None:
                    session.delete(row)
                    session.commit()
        except Exception:
            raise SecretStoreUnavailable() from None


def build_secret_store(*, session_factory: Callable[[], Session] | None = None) -> SecretStore | None:
    """Select storage by explicit configuration, shared by API and background jobs."""
    backend = os.getenv("SECRET_STORE_BACKEND", "windows").strip().lower()
    if backend == "windows":
        try:
            return WindowsCredentialManagerSecretStore()
        except SecretStoreUnavailable:
            return None
    if backend != "postgres_encrypted":
        raise ValueError("SECRET_STORE_BACKEND must be windows or postgres_encrypted")
    try:
        cipher = SecretCipher(os.getenv("SECRET_STORE_MASTER_KEY", "").strip())
    except (ValueError, TypeError):
        raise ValueError("SECRET_STORE_MASTER_KEY must be a Base64-encoded 32-byte key") from None
    try:
        key_version = int(os.getenv("SECRET_STORE_KEY_VERSION", "1"))
    except ValueError:
        raise ValueError("SECRET_STORE_KEY_VERSION must be a positive integer") from None
    if session_factory is None:
        from backend.app.db import SessionLocal
        session_factory = SessionLocal
    return PostgresEncryptedSecretStore(session_factory, cipher, key_version=key_version)
