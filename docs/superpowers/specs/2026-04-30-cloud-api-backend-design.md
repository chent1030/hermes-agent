# Cloud API Backend Design

**Date:** 2026-04-30
**Status:** Approved for implementation planning

## Goal

Build the first production-shaped cloud management backend for Hermes Desktop SaaS.
The backend manages tenants, members, model entitlements, encrypted API-key
records, public skill/agent marketplace metadata, subscriptions, and the desktop
sync contract.

This work does not move agent execution or conversation data to the cloud.
Hermes conversations, memories, sessions, and tools remain local under the
desktop data directory.

## Scope

Included:

- New independent `cloud_api/` Python package.
- FastAPI application factory and `python -m cloud_api` entrypoint.
- SQLAlchemy 2.0 ORM models and Alembic migrations.
- PostgreSQL local development through `docker-compose.cloud.yml`.
- JWT RS256 access and refresh token helpers.
- Tenant and membership APIs with `owner` and `member` roles.
- Model entitlement APIs scoped by tenant.
- Encrypted API-key record storage with envelope fields.
- Skill/agent marketplace metadata and version records.
- Tenant subscriptions to marketplace package versions.
- `/sync` API for desktop clients to fetch models, encrypted key records,
  subscribed packages, and remote config metadata.
- Tests using the repository test wrapper.

Excluded from this slice:

- Cloud management frontend.
- Desktop packaging.
- Uploading or storing actual package zip files.
- Real payment/billing and quotas enforcement.
- Real OAuth provider login.
- Hardware-backed device key storage.
- Uploading local conversation content.

## Architecture

`cloud_api/` is a separate backend surface next to `local_api/`. It does not
import or mutate `run_agent.py`, `agent/`, or the local desktop API internals.

Planned package layout:

```text
cloud_api/
  __init__.py
  __main__.py
  app.py
  config.py
  database.py
  security.py
  models.py
  schemas.py
  routers/
    auth.py
    tenants.py
    entitlements.py
    marketplace.py
    sync.py
alembic/
  env.py
  versions/
```

The app is created through `create_cloud_api_app(settings=None)`. Tests can
inject a temporary database URL and deterministic JWT keys without importing
production configuration.

## Data Model

Core tables:

- `users`: email, display name, `password_hash`, status. Plaintext passwords
  are never stored.
- `organizations`: tenant name, slug, status.
- `organization_members`: user, organization, role (`owner` or `member`).
- `model_entitlements`: organization, provider, model, enabled flag, metadata.
- `api_key_records`: organization, provider, label, encrypted payload fields,
  active flag, rotation metadata.
- `marketplace_packages`: package type (`skill` or `agent`), name, publisher,
  visibility, status.
- `marketplace_versions`: package, version, manifest JSON, checksum, signature
  fields, release status.
- `subscriptions`: organization, package version, enabled flag.
- `remote_configs`: organization-scoped desktop config payload and version.

All tenant-owned data includes `organization_id`. API handlers must derive the
active organization from the authenticated principal and membership, not from
trusted client input alone.

## Authentication

This slice implements local username/password-compatible auth scaffolding and
JWT issuance. It is intentionally simple but production-shaped:

- Access tokens: RS256 JWT, short TTL.
- Refresh tokens: RS256 JWT, longer TTL.
- Claims include `sub`, `org`, `role`, `typ`, `iat`, and `exp`.
- Protected APIs require a valid access token.
- Owner-only APIs reject member tokens.

Real OAuth login can replace or extend the login router later without changing
the tenant, entitlement, marketplace, or sync contracts.

## API Key Encryption

The database stores encrypted API-key records only. The first implementation
uses an application-level encryption helper with deterministic test injection.

Stored fields include:

- `ciphertext`
- `nonce`
- `key_version`
- `algorithm`
- `created_at`
- `rotated_at`

The cloud backend returns encrypted key records through `/sync`; it does not
return plaintext API keys. Desktop-side device-key decryption is a later slice.

## Desktop Sync Contract

`POST /sync` returns the organization-scoped state needed by the desktop client:

```json
{
  "organization": {"id": "...", "slug": "...", "name": "..."},
  "models": [{"provider": "openai", "model": "gpt-5.2", "enabled": true}],
  "api_keys": [{"provider": "openai", "label": "team", "ciphertext": "..."}],
  "skills": [{"name": "example", "version": "1.0.0", "checksum": "..."}],
  "agents": [],
  "config": {"version": 1, "payload": {}}
}
```

The request may include desktop metadata such as app version and cached sync
versions. The server must not require or accept local conversation data.

## Local Development

`docker-compose.cloud.yml` provides PostgreSQL for development. The cloud API
reads configuration from environment variables:

- `CLOUD_API_DATABASE_URL`
- `CLOUD_API_JWT_PRIVATE_KEY`
- `CLOUD_API_JWT_PUBLIC_KEY`
- `CLOUD_API_KEY_ENCRYPTION_SECRET`

Tests can use SQLite in a temporary directory to avoid requiring Docker in CI.

## Testing

Required test coverage:

- App factory loads without production environment variables when test settings
  are injected.
- SQLAlchemy metadata and Alembic environment load successfully.
- JWT access/refresh token creation and validation.
- Tenant membership role checks.
- Owner-only model entitlement mutation.
- API-key records are persisted encrypted and never expose plaintext in sync.
- Marketplace packages, versions, and subscriptions are tenant scoped.
- `/sync` returns the expected desktop contract and excludes other tenants.

Tests must run through `scripts/run_tests.sh`, not direct `pytest`.

## Constraints

- Do not modify `agent/` or `run_agent.py`.
- Keep cloud backend independent from local desktop API internals.
- Do not hardcode secrets in source or tests.
- Do not add cloud code paths that upload conversations, messages, memories, or
  session transcripts.
- Use `uv` for dependency lock updates.
