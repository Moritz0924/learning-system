# Docker SecretStore repair implementation plan

**Goal:** Restore user model secret saving and connection testing in the running Docker environment.

**Architecture:** Reuse the existing SecretStore protocol, EncryptedSecret table and SecretCipher. Add a short-session encrypted database implementation, selected explicitly through environment configuration. Keep the existing reference lifecycle and API/Worker injection seam.

**Spec:** C:/Users/hp/Desktop/登录鉴权架构重构.md, with the user's direct authorization to complete the repair rather than stop at training stages.

## Constraints and decisions

- AES-256-GCM, random 12-byte nonce, secret_ref as AAD; no plaintext credentials in database or logs.
- SECRET_STORE_BACKEND selects windows or postgres_encrypted; never select by host OS.
- Missing/invalid encryption configuration fails fast; never generate a key during application startup.
- Provision one persistent master key in ignored root .env, only if not already configured and no encrypted records exist.
- Keep existing user data, authentication, Tutor/RAG logic, transaction boundaries and Windows implementation.
- Work in the current checkout because the running application depends on substantial existing uncommitted work. No resets, broad staging, commits or worktree migration.

## Tasks

- [x] Add failing tests for persistent encrypted CRUD, wrong key/AAD/tampering/version, unavailable DB and factory validation; exercise SQLite and an isolated real PostgreSQL schema.
- [x] Implement PostgresEncryptedSecretStore and configuration factory; retain get_secret_store as the shared API/Worker seam and validate configuration at startup.
- [x] Wire consistent Compose environment, document one-time master-key provisioning, and correct frontend save/connection failure messages with regression coverage.
- [x] Run targeted and full backend tests, frontend unit/lint/type checks, and browser verification against real APIs.
- [x] Rebuild services without deleting volumes; verify API save, test, cross-user denial, encrypted persistence through restart and Worker retrieval; remove diagnostic records.
- [x] Review the final diff and document evidence and unverified remote-provider limits.

## Review focus

- Missing/wrong master key, invalid backend/version: fail safely without exposing input values.
- Old references with no recoverable payload: report missing credential, never claim saved.
- Separate store operations: failure rolls back its own transaction; existing router compensation remains.
- API responses: never expose ciphertext, plaintext keys or provider error bodies.
- Unsaved password field: testing uses persisted credentials, so the UI must explain saving before testing.
