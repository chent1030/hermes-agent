# Cloud API Backend Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a production-shaped FastAPI cloud backend for Hermes Desktop SaaS with tenants, RS256 JWT auth, PostgreSQL/Alembic persistence, model entitlements, encrypted API-key records, marketplace subscriptions, and a desktop `/sync` contract.

**Architecture:** Add an independent `cloud_api/` package next to `local_api/`; it must not import or modify `agent/` or `run_agent.py`. SQLAlchemy owns the persistence model, Alembic owns migrations, routers expose tenant-scoped APIs, and tests inject temporary SQLite settings so CI does not require Docker.

**Tech Stack:** FastAPI, SQLAlchemy 2.0, Alembic, PostgreSQL via `psycopg`, PyJWT RS256, Pydantic v2, pytest through `scripts/run_tests.sh`, uv for dependency locking.

---

## File Structure

Create:

- `cloud_api/__init__.py` — package marker and public app factory export.
- `cloud_api/__main__.py` — `python -m cloud_api` server entrypoint.
- `cloud_api/app.py` — FastAPI app factory and router registration.
- `cloud_api/config.py` — settings object with environment loading and test injection.
- `cloud_api/database.py` — engine/session factory and dependency helpers.
- `cloud_api/models.py` — SQLAlchemy ORM models.
- `cloud_api/schemas.py` — Pydantic request/response models.
- `cloud_api/security.py` — password hashing, RS256 JWT, API-key envelope encryption.
- `cloud_api/routers/auth.py` — auth and token routes.
- `cloud_api/routers/tenants.py` — tenant and member routes.
- `cloud_api/routers/entitlements.py` — model entitlement and encrypted API-key routes.
- `cloud_api/routers/marketplace.py` — package, version, and subscription routes.
- `cloud_api/routers/sync.py` — desktop `/sync` route.
- `cloud_api/routers/__init__.py` — router package marker.
- `alembic.ini` — Alembic configuration.
- `alembic/env.py` — Alembic metadata loader for `cloud_api.models.Base`.
- `alembic/versions/20260430_0001_cloud_api_initial.py` — initial schema migration.
- `docker-compose.cloud.yml` — local PostgreSQL service for cloud API development.
- `tests/cloud_api/conftest.py` — isolated test app/database fixtures.
- `tests/cloud_api/test_app.py`
- `tests/cloud_api/test_security.py`
- `tests/cloud_api/test_tenants.py`
- `tests/cloud_api/test_entitlements.py`
- `tests/cloud_api/test_marketplace.py`
- `tests/cloud_api/test_sync.py`
- `tests/cloud_api/test_alembic.py`

Modify:

- `pyproject.toml` — add cloud backend dependencies and include `cloud_api` package.
- `uv.lock` — update through `uv lock`.

## Task 1: Add Cloud Dependencies And Package Skeleton

**Files:**

- Modify: `pyproject.toml`
- Modify: `uv.lock`
- Create: `cloud_api/__init__.py`
- Create: `cloud_api/app.py`
- Create: `cloud_api/config.py`
- Create: `cloud_api/__main__.py`
- Test: `tests/cloud_api/test_app.py`

- [ ] **Step 1: Write the failing app factory test**

Create `tests/cloud_api/test_app.py`:

```python
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from cloud_api.app import create_cloud_api_app
from cloud_api.config import CloudAPISettings


def _test_rsa_pair() -> tuple[str, str]:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode("utf-8")
    public_pem = key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("utf-8")
    return private_pem, public_pem


def test_create_cloud_api_app_has_health_route(tmp_path):
    private_key, public_key = _test_rsa_pair()
    settings = CloudAPISettings(
        database_url=f"sqlite:///{tmp_path / 'cloud.db'}",
        jwt_private_key=private_key,
        jwt_public_key=public_key,
        key_encryption_secret="test-encryption-secret",
    )

    app = create_cloud_api_app(settings=settings)

    route_paths = {route.path for route in app.routes}
    assert "/health" in route_paths
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
scripts/run_tests.sh tests/cloud_api/test_app.py::test_create_cloud_api_app_has_health_route -q --tb=no
```

Expected: FAIL because `cloud_api` does not exist.

- [ ] **Step 3: Add dependencies**

Edit `pyproject.toml` and append these dependencies to `[project.dependencies]`:

```toml
  "sqlalchemy>=2.0.44,<3",
  "alembic>=1.17.2,<2",
  "psycopg[binary]>=3.2.13,<4",
  "email-validator>=2.3.0,<3",
  "cryptography>=46.0.0,<47",
```

Edit `[tool.setuptools.packages.find]` and include `cloud_api`:

```toml
include = ["agent", "agent.*", "tools", "tools.*", "hermes_cli", "gateway", "gateway.*", "tui_gateway", "tui_gateway.*", "cron", "acp_adapter", "plugins", "plugins.*", "cloud_api", "cloud_api.*"]
```

Run:

```bash
uv lock
```

Expected: `uv.lock` updates successfully.

- [ ] **Step 4: Create minimal package files**

Create `cloud_api/config.py`:

```python
from __future__ import annotations

from dataclasses import dataclass
import os


@dataclass(frozen=True)
class CloudAPISettings:
    database_url: str
    jwt_private_key: str
    jwt_public_key: str
    key_encryption_secret: str
    access_token_ttl_seconds: int = 3600
    refresh_token_ttl_seconds: int = 60 * 60 * 24 * 30

    @classmethod
    def from_env(cls) -> "CloudAPISettings":
        return cls(
            database_url=os.environ["CLOUD_API_DATABASE_URL"],
            jwt_private_key=os.environ["CLOUD_API_JWT_PRIVATE_KEY"],
            jwt_public_key=os.environ["CLOUD_API_JWT_PUBLIC_KEY"],
            key_encryption_secret=os.environ["CLOUD_API_KEY_ENCRYPTION_SECRET"],
            access_token_ttl_seconds=int(os.getenv("CLOUD_API_ACCESS_TOKEN_TTL_SECONDS", "3600")),
            refresh_token_ttl_seconds=int(os.getenv("CLOUD_API_REFRESH_TOKEN_TTL_SECONDS", str(60 * 60 * 24 * 30))),
        )
```

Create `cloud_api/app.py`:

```python
from __future__ import annotations

from fastapi import FastAPI

from cloud_api.config import CloudAPISettings


def create_cloud_api_app(*, settings: CloudAPISettings | None = None) -> FastAPI:
    app = FastAPI(title="Hermes Cloud API", version="0.1.0")
    app.state.settings = settings or CloudAPISettings.from_env()

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "hermes-cloud-api"}

    return app
```

Create `cloud_api/__init__.py`:

```python
from cloud_api.app import create_cloud_api_app

__all__ = ["create_cloud_api_app"]
```

Create `cloud_api/__main__.py`:

```python
from __future__ import annotations

import argparse
from collections.abc import Sequence

import uvicorn

from cloud_api.app import create_cloud_api_app


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run Hermes Cloud API")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8787)
    parser.add_argument("--log-level", default="info")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    uvicorn.run(create_cloud_api_app(), host=args.host, port=args.port, log_level=args.log_level)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 5: Run test to verify it passes**

Run:

```bash
scripts/run_tests.sh tests/cloud_api/test_app.py -q --tb=no
```

Expected: PASS.

- [ ] **Step 6: Commit**

Run:

```bash
git add pyproject.toml uv.lock cloud_api tests/cloud_api/test_app.py
git commit -m "feat(cloud): add cloud api app skeleton"
```

## Task 2: Add Database Models And Alembic Migration

**Files:**

- Create: `cloud_api/database.py`
- Create: `cloud_api/models.py`
- Create: `alembic.ini`
- Create: `alembic/env.py`
- Create: `alembic/versions/20260430_0001_cloud_api_initial.py`
- Modify: `cloud_api/app.py`
- Test: `tests/cloud_api/conftest.py`
- Test: `tests/cloud_api/test_alembic.py`
- Test: `tests/cloud_api/test_app.py`

- [ ] **Step 1: Write failing metadata and app database tests**

Create `tests/cloud_api/conftest.py`:

```python
from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from cloud_api.app import create_cloud_api_app
from cloud_api.config import CloudAPISettings
from cloud_api.database import create_session_factory
from cloud_api.models import Base
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa


def _test_rsa_pair() -> tuple[str, str]:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode("utf-8")
    public_pem = key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("utf-8")
    return private_pem, public_pem


@pytest.fixture
def cloud_settings(tmp_path) -> CloudAPISettings:
    private_key, public_key = _test_rsa_pair()
    return CloudAPISettings(
        database_url=f"sqlite:///{tmp_path / 'cloud.db'}",
        jwt_private_key=private_key,
        jwt_public_key=public_key,
        key_encryption_secret="test-encryption-secret",
    )


@pytest.fixture
def cloud_client(cloud_settings: CloudAPISettings) -> Iterator[TestClient]:
    engine, session_factory = create_session_factory(cloud_settings.database_url)
    Base.metadata.create_all(engine)
    app = create_cloud_api_app(settings=cloud_settings, session_factory=session_factory)
    with TestClient(app) as client:
        yield client
    Base.metadata.drop_all(engine)
    engine.dispose()
```

Append to `tests/cloud_api/test_app.py`:

```python
def test_health_route_uses_database_session(cloud_client):
    response = cloud_client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "hermes-cloud-api"}
```

Create `tests/cloud_api/test_alembic.py`:

```python
from pathlib import Path

from cloud_api.models import Base


def test_cloud_api_metadata_contains_required_tables():
    assert {
        "users",
        "organizations",
        "organization_members",
        "model_entitlements",
        "api_key_records",
        "marketplace_packages",
        "marketplace_versions",
        "subscriptions",
        "remote_configs",
    }.issubset(Base.metadata.tables)


def test_initial_alembic_migration_exists():
    migration = Path("alembic/versions/20260430_0001_cloud_api_initial.py")

    assert migration.exists()
    text = migration.read_text(encoding="utf-8")
    assert "create_table" in text
    assert "organizations" in text
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```bash
scripts/run_tests.sh tests/cloud_api/test_app.py tests/cloud_api/test_alembic.py -q --tb=no
```

Expected: FAIL because database files and models do not exist.

- [ ] **Step 3: Implement database helper**

Create `cloud_api/database.py`:

```python
from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker


def create_session_factory(database_url: str) -> tuple[object, sessionmaker[Session]]:
    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
    engine = create_engine(database_url, future=True, connect_args=connect_args)
    return engine, sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db_session(session_factory: sessionmaker[Session]) -> Generator[Session, None, None]:
    session = session_factory()
    try:
        yield session
    finally:
        session.close()
```

- [ ] **Step 4: Implement ORM models**

Create `cloud_api/models.py`:

```python
from __future__ import annotations

from datetime import datetime, timezone
import uuid

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import JSON


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)

    memberships: Mapped[list["OrganizationMember"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Organization(Base):
    __tablename__ = "organizations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)

    members: Mapped[list["OrganizationMember"]] = relationship(back_populates="organization", cascade="all, delete-orphan")


class OrganizationMember(Base):
    __tablename__ = "organization_members"
    __table_args__ = (UniqueConstraint("organization_id", "user_id", name="uq_org_member_user"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)

    organization: Mapped[Organization] = relationship(back_populates="members")
    user: Mapped[User] = relationship(back_populates="memberships")


class ModelEntitlement(Base):
    __tablename__ = "model_entitlements"
    __table_args__ = (UniqueConstraint("organization_id", "provider", "model", name="uq_model_entitlement"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(80), nullable=False)
    model: Mapped[str] = mapped_column(String(160), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    extra: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class ApiKeyRecord(Base):
    __tablename__ = "api_key_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(80), nullable=False)
    label: Mapped[str] = mapped_column(String(120), nullable=False)
    ciphertext: Mapped[str] = mapped_column(Text, nullable=False)
    nonce: Mapped[str] = mapped_column(String(80), nullable=False)
    key_version: Mapped[str] = mapped_column(String(40), nullable=False)
    algorithm: Mapped[str] = mapped_column(String(80), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    rotated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class MarketplacePackage(Base):
    __tablename__ = "marketplace_packages"
    __table_args__ = (UniqueConstraint("package_type", "name", name="uq_marketplace_package_type_name"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    package_type: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    publisher: Mapped[str] = mapped_column(String(160), nullable=False)
    visibility: Mapped[str] = mapped_column(String(32), default="public", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)


class MarketplaceVersion(Base):
    __tablename__ = "marketplace_versions"
    __table_args__ = (UniqueConstraint("package_id", "version", name="uq_marketplace_version"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    package_id: Mapped[str] = mapped_column(ForeignKey("marketplace_packages.id"), nullable=False, index=True)
    version: Mapped[str] = mapped_column(String(80), nullable=False)
    manifest: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    checksum: Mapped[str] = mapped_column(String(160), nullable=False)
    signature: Mapped[str] = mapped_column(Text, nullable=False)
    release_status: Mapped[str] = mapped_column(String(32), default="released", nullable=False)


class Subscription(Base):
    __tablename__ = "subscriptions"
    __table_args__ = (UniqueConstraint("organization_id", "version_id", name="uq_subscription_org_version"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), nullable=False, index=True)
    version_id: Mapped[str] = mapped_column(ForeignKey("marketplace_versions.id"), nullable=False, index=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class RemoteConfig(Base):
    __tablename__ = "remote_configs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), unique=True, nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
```

- [ ] **Step 5: Wire session factory into app**

Update `cloud_api/app.py`:

```python
from __future__ import annotations

from fastapi import FastAPI
from sqlalchemy.orm import Session, sessionmaker

from cloud_api.config import CloudAPISettings
from cloud_api.database import create_session_factory


def create_cloud_api_app(
    *,
    settings: CloudAPISettings | None = None,
    session_factory: sessionmaker[Session] | None = None,
) -> FastAPI:
    app = FastAPI(title="Hermes Cloud API", version="0.1.0")
    resolved_settings = settings or CloudAPISettings.from_env()
    app.state.settings = resolved_settings
    if session_factory is None:
        engine, session_factory = create_session_factory(resolved_settings.database_url)
        app.state.engine = engine
    app.state.session_factory = session_factory

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "hermes-cloud-api"}

    return app
```

- [ ] **Step 6: Add Alembic files**

Create `alembic.ini`:

```ini
[alembic]
script_location = alembic
prepend_sys_path = .

[loggers]
keys = root,sqlalchemy,alembic

[handlers]
keys = console

[formatters]
keys = generic

[logger_root]
level = WARN
handlers = console

[logger_sqlalchemy]
level = WARN
handlers =
qualname = sqlalchemy.engine

[logger_alembic]
level = INFO
handlers =
qualname = alembic

[handler_console]
class = StreamHandler
args = (sys.stderr,)
level = NOTSET
formatter = generic

[formatter_generic]
format = %(levelname)-5.5s [%(name)s] %(message)s
datefmt = %H:%M:%S
```

Create `alembic/env.py`:

```python
from __future__ import annotations

from logging.config import fileConfig
import os

from alembic import context
from sqlalchemy import engine_from_config, pool

from cloud_api.models import Base

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _database_url() -> str:
    return os.environ.get("CLOUD_API_DATABASE_URL", "sqlite:///cloud-api.db")


def run_migrations_offline() -> None:
    context.configure(
        url=_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = _database_url()
    connectable = engine_from_config(section, prefix="sqlalchemy.", poolclass=pool.NullPool)
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
```

Create `alembic/versions/20260430_0001_cloud_api_initial.py`:

```python
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "20260430_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("display_name", sa.String(length=200), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "organizations",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_organizations_slug", "organizations", ["slug"], unique=True)

    op.create_table(
        "marketplace_packages",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("package_type", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("publisher", sa.String(length=160), nullable=False),
        sa.Column("visibility", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.UniqueConstraint("package_type", "name", name="uq_marketplace_package_type_name"),
    )

    op.create_table(
        "organization_members",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("organization_id", sa.String(length=36), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("user_id", sa.String(length=36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("organization_id", "user_id", name="uq_org_member_user"),
    )
    op.create_index("ix_organization_members_organization_id", "organization_members", ["organization_id"])
    op.create_index("ix_organization_members_user_id", "organization_members", ["user_id"])

    op.create_table(
        "model_entitlements",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("organization_id", sa.String(length=36), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("provider", sa.String(length=80), nullable=False),
        sa.Column("model", sa.String(length=160), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("extra", sa.JSON(), nullable=False),
        sa.UniqueConstraint("organization_id", "provider", "model", name="uq_model_entitlement"),
    )
    op.create_index("ix_model_entitlements_organization_id", "model_entitlements", ["organization_id"])

    op.create_table(
        "api_key_records",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("organization_id", sa.String(length=36), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("provider", sa.String(length=80), nullable=False),
        sa.Column("label", sa.String(length=120), nullable=False),
        sa.Column("ciphertext", sa.Text(), nullable=False),
        sa.Column("nonce", sa.String(length=80), nullable=False),
        sa.Column("key_version", sa.String(length=40), nullable=False),
        sa.Column("algorithm", sa.String(length=80), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("rotated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_api_key_records_organization_id", "api_key_records", ["organization_id"])

    op.create_table(
        "marketplace_versions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("package_id", sa.String(length=36), sa.ForeignKey("marketplace_packages.id"), nullable=False),
        sa.Column("version", sa.String(length=80), nullable=False),
        sa.Column("manifest", sa.JSON(), nullable=False),
        sa.Column("checksum", sa.String(length=160), nullable=False),
        sa.Column("signature", sa.Text(), nullable=False),
        sa.Column("release_status", sa.String(length=32), nullable=False),
        sa.UniqueConstraint("package_id", "version", name="uq_marketplace_version"),
    )
    op.create_index("ix_marketplace_versions_package_id", "marketplace_versions", ["package_id"])

    op.create_table(
        "subscriptions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("organization_id", sa.String(length=36), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("version_id", sa.String(length=36), sa.ForeignKey("marketplace_versions.id"), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.UniqueConstraint("organization_id", "version_id", name="uq_subscription_org_version"),
    )
    op.create_index("ix_subscriptions_organization_id", "subscriptions", ["organization_id"])
    op.create_index("ix_subscriptions_version_id", "subscriptions", ["version_id"])

    op.create_table(
        "remote_configs",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("organization_id", sa.String(length=36), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
    )
    op.create_index("ix_remote_configs_organization_id", "remote_configs", ["organization_id"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_remote_configs_organization_id", table_name="remote_configs")
    op.drop_table("remote_configs")
    op.drop_index("ix_subscriptions_version_id", table_name="subscriptions")
    op.drop_index("ix_subscriptions_organization_id", table_name="subscriptions")
    op.drop_table("subscriptions")
    op.drop_index("ix_marketplace_versions_package_id", table_name="marketplace_versions")
    op.drop_table("marketplace_versions")
    op.drop_index("ix_api_key_records_organization_id", table_name="api_key_records")
    op.drop_table("api_key_records")
    op.drop_index("ix_model_entitlements_organization_id", table_name="model_entitlements")
    op.drop_table("model_entitlements")
    op.drop_index("ix_organization_members_user_id", table_name="organization_members")
    op.drop_index("ix_organization_members_organization_id", table_name="organization_members")
    op.drop_table("organization_members")
    op.drop_table("marketplace_packages")
    op.drop_index("ix_organizations_slug", table_name="organizations")
    op.drop_table("organizations")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
```

- [ ] **Step 7: Run tests to verify they pass**

Run:

```bash
scripts/run_tests.sh tests/cloud_api/test_app.py tests/cloud_api/test_alembic.py -q --tb=no
```

Expected: PASS.

- [ ] **Step 8: Commit**

Run:

```bash
git add cloud_api/database.py cloud_api/models.py cloud_api/app.py alembic.ini alembic tests/cloud_api
git commit -m "feat(cloud): add database models and alembic migration"
```

## Task 3: Implement Security Helpers

**Files:**

- Create: `cloud_api/security.py`
- Test: `tests/cloud_api/test_security.py`

- [ ] **Step 1: Write failing security tests**

Create `tests/cloud_api/test_security.py`:

```python
from datetime import datetime, timezone

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
import pytest

from cloud_api.security import (
    decrypt_api_key,
    encrypt_api_key,
    hash_password,
    issue_token,
    verify_password,
    verify_token,
)


def _rsa_pair() -> tuple[str, str]:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode("utf-8")
    public_pem = key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("utf-8")
    return private_pem, public_pem


def test_hash_password_never_returns_plaintext():
    digest = hash_password("secret")

    assert digest != "secret"
    assert verify_password("secret", digest)
    assert not verify_password("wrong", digest)


def test_issue_and_verify_rs256_access_token():
    private_key, public_key = _rsa_pair()
    token = issue_token(
        private_key=private_key,
        subject="user-1",
        organization_id="org-1",
        role="owner",
        token_type="access",
        ttl_seconds=60,
    )

    claims = verify_token(token, public_key=public_key, expected_type="access")

    assert claims["sub"] == "user-1"
    assert claims["org"] == "org-1"
    assert claims["role"] == "owner"
    assert claims["typ"] == "access"
    assert datetime.fromtimestamp(claims["exp"], tz=timezone.utc) > datetime.now(timezone.utc)


def test_verify_token_rejects_wrong_type():
    private_key, public_key = _rsa_pair()
    token = issue_token(
        private_key=private_key,
        subject="user-1",
        organization_id="org-1",
        role="owner",
        token_type="refresh",
        ttl_seconds=60,
    )

    with pytest.raises(ValueError, match="token type"):
        verify_token(token, public_key=public_key, expected_type="access")


def test_api_key_encryption_round_trip_and_hides_plaintext():
    envelope = encrypt_api_key("sk-test", secret="32-byte-test-secret")

    assert envelope["ciphertext"] != "sk-test"
    assert envelope["algorithm"] == "fernet"
    assert decrypt_api_key(envelope, secret="32-byte-test-secret") == "sk-test"
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```bash
scripts/run_tests.sh tests/cloud_api/test_security.py -q --tb=no
```

Expected: FAIL because `cloud_api.security` does not exist.

- [ ] **Step 3: Implement security helpers**

Create `cloud_api/security.py`:

```python
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import base64
import hashlib
import hmac
import os
from typing import Any

from cryptography.fernet import Fernet
import jwt


def hash_password(password: str, *, salt: bytes | None = None) -> str:
    salt = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000)
    return "pbkdf2_sha256$200000$" + base64.urlsafe_b64encode(salt).decode("ascii") + "$" + base64.urlsafe_b64encode(digest).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        algorithm, iterations, salt_b64, digest_b64 = password_hash.split("$", 3)
    except ValueError:
        return False
    if algorithm != "pbkdf2_sha256":
        return False
    salt = base64.urlsafe_b64decode(salt_b64.encode("ascii"))
    expected = base64.urlsafe_b64decode(digest_b64.encode("ascii"))
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, int(iterations))
    return hmac.compare_digest(actual, expected)


def issue_token(
    *,
    private_key: str,
    subject: str,
    organization_id: str,
    role: str,
    token_type: str,
    ttl_seconds: int,
) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": subject,
        "org": organization_id,
        "role": role,
        "typ": token_type,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=ttl_seconds)).timestamp()),
    }
    return jwt.encode(payload, private_key, algorithm="RS256")


def verify_token(token: str, *, public_key: str, expected_type: str) -> dict[str, Any]:
    claims = jwt.decode(token, public_key, algorithms=["RS256"])
    if claims.get("typ") != expected_type:
        raise ValueError(f"Unexpected token type: {claims.get('typ')}")
    return claims


def _fernet(secret: str) -> Fernet:
    digest = hashlib.sha256(secret.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_api_key(plaintext: str, *, secret: str, key_version: str = "v1") -> dict[str, str]:
    token = _fernet(secret).encrypt(plaintext.encode("utf-8")).decode("utf-8")
    return {
        "ciphertext": token,
        "nonce": "",
        "key_version": key_version,
        "algorithm": "fernet",
    }


def decrypt_api_key(envelope: dict[str, str], *, secret: str) -> str:
    return _fernet(secret).decrypt(envelope["ciphertext"].encode("utf-8")).decode("utf-8")
```

- [ ] **Step 4: Run tests to verify they pass**

Run:

```bash
scripts/run_tests.sh tests/cloud_api/test_security.py -q --tb=no
```

Expected: PASS.

- [ ] **Step 5: Commit**

Run:

```bash
git add cloud_api/security.py tests/cloud_api/test_security.py
git commit -m "feat(cloud): add jwt and api key security helpers"
```

## Task 4: Implement Auth And Tenant Membership APIs

**Files:**

- Create: `cloud_api/schemas.py`
- Create: `cloud_api/routers/__init__.py`
- Create: `cloud_api/routers/auth.py`
- Create: `cloud_api/routers/tenants.py`
- Modify: `cloud_api/app.py`
- Test: `tests/cloud_api/test_tenants.py`

- [ ] **Step 1: Write failing tenant auth tests**

Create `tests/cloud_api/test_tenants.py`:

```python
def _register_owner(client):
    response = client.post(
        "/auth/register",
        json={
            "email": "owner@example.com",
            "password": "secret-password",
            "display_name": "Owner",
            "organization_name": "Acme Team",
            "organization_slug": "acme",
        },
    )
    assert response.status_code == 200
    return response.json()


def test_register_owner_creates_tenant_and_tokens(cloud_client):
    payload = _register_owner(cloud_client)

    assert payload["user"]["email"] == "owner@example.com"
    assert payload["organization"]["slug"] == "acme"
    assert payload["membership"]["role"] == "owner"
    assert payload["access_token"]
    assert payload["refresh_token"]


def test_owner_can_list_members(cloud_client):
    payload = _register_owner(cloud_client)

    response = cloud_client.get(
        "/tenants/current/members",
        headers={"Authorization": f"Bearer {payload['access_token']}"},
    )

    assert response.status_code == 200
    assert response.json()["members"][0]["email"] == "owner@example.com"


def test_member_cannot_invite_member(cloud_client):
    owner = _register_owner(cloud_client)
    invite = cloud_client.post(
        "/tenants/current/members",
        headers={"Authorization": f"Bearer {owner['access_token']}"},
        json={"email": "member@example.com", "display_name": "Member", "role": "member"},
    )
    assert invite.status_code == 200
    member_token = invite.json()["access_token"]

    denied = cloud_client.post(
        "/tenants/current/members",
        headers={"Authorization": f"Bearer {member_token}"},
        json={"email": "other@example.com", "display_name": "Other", "role": "member"},
    )

    assert denied.status_code == 403
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```bash
scripts/run_tests.sh tests/cloud_api/test_tenants.py -q --tb=no
```

Expected: FAIL because auth and tenant routers do not exist.

- [ ] **Step 3: Add schemas**

Create `cloud_api/schemas.py` with Pydantic models for:

```python
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    display_name: str
    organization_name: str
    organization_slug: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class InviteMemberRequest(BaseModel):
    email: EmailStr
    display_name: str
    role: Literal["owner", "member"] = "member"


class UserOut(BaseModel):
    id: str
    email: str
    display_name: str


class OrganizationOut(BaseModel):
    id: str
    name: str
    slug: str


class MembershipOut(BaseModel):
    role: str


class AuthResponse(BaseModel):
    user: UserOut
    organization: OrganizationOut
    membership: MembershipOut
    access_token: str
    refresh_token: str


class MembersResponse(BaseModel):
    members: list[dict[str, Any]]
```

- [ ] **Step 4: Implement auth router**

Create `cloud_api/routers/auth.py` with:

```python
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from cloud_api.models import Organization, OrganizationMember, User
from cloud_api.schemas import AuthResponse, LoginRequest, RegisterRequest
from cloud_api.security import hash_password, issue_token, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


def _tokens(request: Request, *, user_id: str, organization_id: str, role: str) -> tuple[str, str]:
    settings = request.app.state.settings
    return (
        issue_token(
            private_key=settings.jwt_private_key,
            subject=user_id,
            organization_id=organization_id,
            role=role,
            token_type="access",
            ttl_seconds=settings.access_token_ttl_seconds,
        ),
        issue_token(
            private_key=settings.jwt_private_key,
            subject=user_id,
            organization_id=organization_id,
            role=role,
            token_type="refresh",
            ttl_seconds=settings.refresh_token_ttl_seconds,
        ),
    )


def _auth_response(request: Request, user: User, organization: Organization, membership: OrganizationMember) -> AuthResponse:
    access_token, refresh_token = _tokens(request, user_id=user.id, organization_id=organization.id, role=membership.role)
    return AuthResponse(
        user={"id": user.id, "email": user.email, "display_name": user.display_name},
        organization={"id": organization.id, "name": organization.name, "slug": organization.slug},
        membership={"role": membership.role},
        access_token=access_token,
        refresh_token=refresh_token,
    )


@router.post("/register", response_model=AuthResponse)
def register(payload: RegisterRequest, request: Request):
    session_factory = request.app.state.session_factory
    with session_factory() as session:
        user = User(email=payload.email, display_name=payload.display_name, password_hash=hash_password(payload.password))
        org = Organization(name=payload.organization_name, slug=payload.organization_slug)
        session.add_all([user, org])
        session.flush()
        membership = OrganizationMember(user_id=user.id, organization_id=org.id, role="owner")
        session.add(membership)
        try:
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            raise HTTPException(status_code=409, detail="User or organization already exists") from exc
        session.refresh(user)
        session.refresh(org)
        session.refresh(membership)
        return _auth_response(request, user, org, membership)


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, request: Request):
    session_factory = request.app.state.session_factory
    with session_factory() as session:
        user = session.scalar(select(User).where(User.email == payload.email))
        if user is None or not verify_password(payload.password, user.password_hash):
            raise HTTPException(status_code=401, detail="Invalid credentials")
        membership = session.scalar(select(OrganizationMember).where(OrganizationMember.user_id == user.id))
        if membership is None:
            raise HTTPException(status_code=403, detail="No organization membership")
        org = session.get(Organization, membership.organization_id)
        return _auth_response(request, user, org, membership)
```

- [ ] **Step 5: Implement tenant router and auth dependency**

Create `cloud_api/routers/tenants.py` with:

```python
from __future__ import annotations

from dataclasses import dataclass

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from cloud_api.models import Organization, OrganizationMember, User
from cloud_api.schemas import InviteMemberRequest, MembersResponse
from cloud_api.security import hash_password, issue_token, verify_token

router = APIRouter(prefix="/tenants", tags=["tenants"])


@dataclass(frozen=True)
class Principal:
    user_id: str
    organization_id: str
    role: str


def get_principal(request: Request) -> Principal:
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    try:
        claims = verify_token(auth[7:].strip(), public_key=request.app.state.settings.jwt_public_key, expected_type="access")
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Invalid bearer token") from exc
    return Principal(user_id=claims["sub"], organization_id=claims["org"], role=claims["role"])


def require_owner(principal: Principal) -> None:
    if principal.role != "owner":
        raise HTTPException(status_code=403, detail="Owner role required")


@router.get("/current/members", response_model=MembersResponse)
def list_members(request: Request):
    principal = get_principal(request)
    session_factory = request.app.state.session_factory
    with session_factory() as session:
        rows = session.execute(
            select(User, OrganizationMember)
            .join(OrganizationMember, OrganizationMember.user_id == User.id)
            .where(OrganizationMember.organization_id == principal.organization_id)
            .order_by(User.email)
        ).all()
        return {
            "members": [
                {"id": user.id, "email": user.email, "display_name": user.display_name, "role": member.role}
                for user, member in rows
            ]
        }


@router.post("/current/members")
def invite_member(payload: InviteMemberRequest, request: Request):
    principal = get_principal(request)
    require_owner(principal)
    session_factory = request.app.state.session_factory
    settings = request.app.state.settings
    with session_factory() as session:
        org = session.get(Organization, principal.organization_id)
        if org is None:
            raise HTTPException(status_code=404, detail="Organization not found")
        user = User(email=payload.email, display_name=payload.display_name, password_hash=hash_password("temporary-password"))
        session.add(user)
        session.flush()
        membership = OrganizationMember(user_id=user.id, organization_id=org.id, role=payload.role)
        session.add(membership)
        session.commit()
        session.refresh(user)
        access_token = issue_token(
            private_key=settings.jwt_private_key,
            subject=user.id,
            organization_id=org.id,
            role=payload.role,
            token_type="access",
            ttl_seconds=settings.access_token_ttl_seconds,
        )
        return {
            "user": {"id": user.id, "email": user.email, "display_name": user.display_name},
            "membership": {"role": payload.role},
            "access_token": access_token,
        }
```

- [ ] **Step 6: Register routers**

Update `cloud_api/app.py` to import and include routers:

```python
from cloud_api.routers import auth, tenants

# inside create_cloud_api_app before health route or before return
app.include_router(auth.router)
app.include_router(tenants.router)
```

Create `cloud_api/routers/__init__.py`:

```python
"""Cloud API routers."""
```

- [ ] **Step 7: Run tenant tests**

Run:

```bash
scripts/run_tests.sh tests/cloud_api/test_tenants.py -q --tb=no
```

Expected: PASS.

- [ ] **Step 8: Commit**

Run:

```bash
git add cloud_api/schemas.py cloud_api/routers cloud_api/app.py tests/cloud_api/test_tenants.py
git commit -m "feat(cloud): add auth and tenant membership apis"
```

## Task 5: Implement Model Entitlements And Encrypted API-Key APIs

**Files:**

- Modify: `cloud_api/schemas.py`
- Create: `cloud_api/routers/entitlements.py`
- Modify: `cloud_api/app.py`
- Test: `tests/cloud_api/test_entitlements.py`

- [ ] **Step 1: Write failing entitlement tests**

Create `tests/cloud_api/test_entitlements.py`:

```python
from tests.cloud_api.test_tenants import _register_owner


def test_owner_can_create_and_list_model_entitlements(cloud_client):
    owner = _register_owner(cloud_client)
    headers = {"Authorization": f"Bearer {owner['access_token']}"}

    created = cloud_client.post(
        "/entitlements/models",
        headers=headers,
        json={"provider": "openai", "model": "gpt-5.2", "enabled": True, "metadata": {"tier": "pro"}},
    )
    assert created.status_code == 200

    listed = cloud_client.get("/entitlements/models", headers=headers)

    assert listed.status_code == 200
    assert listed.json()["models"] == [
        {"provider": "openai", "model": "gpt-5.2", "enabled": True, "metadata": {"tier": "pro"}}
    ]


def test_api_key_record_is_stored_encrypted_and_listed_without_plaintext(cloud_client):
    owner = _register_owner(cloud_client)
    headers = {"Authorization": f"Bearer {owner['access_token']}"}

    response = cloud_client.post(
        "/entitlements/api-keys",
        headers=headers,
        json={"provider": "openai", "label": "team", "plaintext": "sk-test"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["ciphertext"] != "sk-test"
    assert "plaintext" not in payload


def test_member_cannot_create_model_entitlement(cloud_client):
    owner = _register_owner(cloud_client)
    member = cloud_client.post(
        "/tenants/current/members",
        headers={"Authorization": f"Bearer {owner['access_token']}"},
        json={"email": "member2@example.com", "display_name": "Member", "role": "member"},
    ).json()

    denied = cloud_client.post(
        "/entitlements/models",
        headers={"Authorization": f"Bearer {member['access_token']}"},
        json={"provider": "openai", "model": "gpt-5.2", "enabled": True},
    )

    assert denied.status_code == 403
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```bash
scripts/run_tests.sh tests/cloud_api/test_entitlements.py -q --tb=no
```

Expected: FAIL because entitlement router does not exist.

- [ ] **Step 3: Add schemas**

Append to `cloud_api/schemas.py`:

```python
class ModelEntitlementRequest(BaseModel):
    provider: str
    model: str
    enabled: bool = True
    metadata: dict[str, Any] = Field(default_factory=dict)


class ModelEntitlementsResponse(BaseModel):
    models: list[dict[str, Any]]


class ApiKeyCreateRequest(BaseModel):
    provider: str
    label: str
    plaintext: str
```

- [ ] **Step 4: Implement entitlement router**

Create `cloud_api/routers/entitlements.py`:

```python
from __future__ import annotations

from fastapi import APIRouter, Request
from sqlalchemy import select

from cloud_api.models import ApiKeyRecord, ModelEntitlement
from cloud_api.routers.tenants import get_principal, require_owner
from cloud_api.schemas import ApiKeyCreateRequest, ModelEntitlementRequest, ModelEntitlementsResponse
from cloud_api.security import encrypt_api_key

router = APIRouter(prefix="/entitlements", tags=["entitlements"])


@router.get("/models", response_model=ModelEntitlementsResponse)
def list_models(request: Request):
    principal = get_principal(request)
    session_factory = request.app.state.session_factory
    with session_factory() as session:
        rows = session.scalars(
            select(ModelEntitlement)
            .where(ModelEntitlement.organization_id == principal.organization_id)
            .order_by(ModelEntitlement.provider, ModelEntitlement.model)
        ).all()
        return {
            "models": [
                {"provider": row.provider, "model": row.model, "enabled": row.enabled, "metadata": row.extra}
                for row in rows
            ]
        }


@router.post("/models")
def create_model(payload: ModelEntitlementRequest, request: Request):
    principal = get_principal(request)
    require_owner(principal)
    session_factory = request.app.state.session_factory
    with session_factory() as session:
        row = ModelEntitlement(
            organization_id=principal.organization_id,
            provider=payload.provider,
            model=payload.model,
            enabled=payload.enabled,
            extra=payload.metadata,
        )
        session.add(row)
        session.commit()
        return {"provider": row.provider, "model": row.model, "enabled": row.enabled, "metadata": row.extra}


@router.post("/api-keys")
def create_api_key(payload: ApiKeyCreateRequest, request: Request):
    principal = get_principal(request)
    require_owner(principal)
    envelope = encrypt_api_key(payload.plaintext, secret=request.app.state.settings.key_encryption_secret)
    session_factory = request.app.state.session_factory
    with session_factory() as session:
        row = ApiKeyRecord(
            organization_id=principal.organization_id,
            provider=payload.provider,
            label=payload.label,
            ciphertext=envelope["ciphertext"],
            nonce=envelope["nonce"],
            key_version=envelope["key_version"],
            algorithm=envelope["algorithm"],
        )
        session.add(row)
        session.commit()
        return {
            "id": row.id,
            "provider": row.provider,
            "label": row.label,
            "ciphertext": row.ciphertext,
            "nonce": row.nonce,
            "key_version": row.key_version,
            "algorithm": row.algorithm,
            "active": row.active,
        }
```

- [ ] **Step 5: Register router**

Update `cloud_api/app.py`:

```python
from cloud_api.routers import auth, entitlements, tenants

app.include_router(entitlements.router)
```

- [ ] **Step 6: Run tests**

Run:

```bash
scripts/run_tests.sh tests/cloud_api/test_entitlements.py tests/cloud_api/test_tenants.py -q --tb=no
```

Expected: PASS.

- [ ] **Step 7: Commit**

Run:

```bash
git add cloud_api/schemas.py cloud_api/routers/entitlements.py cloud_api/app.py tests/cloud_api/test_entitlements.py
git commit -m "feat(cloud): add model entitlements and encrypted api keys"
```

## Task 6: Implement Marketplace And Subscription APIs

**Files:**

- Modify: `cloud_api/schemas.py`
- Create: `cloud_api/routers/marketplace.py`
- Modify: `cloud_api/app.py`
- Test: `tests/cloud_api/test_marketplace.py`

- [ ] **Step 1: Write failing marketplace tests**

Create `tests/cloud_api/test_marketplace.py`:

```python
from tests.cloud_api.test_tenants import _register_owner


def test_owner_can_publish_package_version_and_subscribe(cloud_client):
    owner = _register_owner(cloud_client)
    headers = {"Authorization": f"Bearer {owner['access_token']}"}

    package = cloud_client.post(
        "/marketplace/packages",
        headers=headers,
        json={"package_type": "skill", "name": "repair-reader", "publisher": "rsy"},
    )
    assert package.status_code == 200
    package_id = package.json()["id"]

    version = cloud_client.post(
        f"/marketplace/packages/{package_id}/versions",
        headers=headers,
        json={
            "version": "1.0.0",
            "manifest": {"entry": "SKILL.md"},
            "checksum": "sha256:test",
            "signature": "sig-test",
        },
    )
    assert version.status_code == 200
    version_id = version.json()["id"]

    subscribe = cloud_client.post(f"/marketplace/versions/{version_id}/subscribe", headers=headers)
    assert subscribe.status_code == 200
    assert subscribe.json()["enabled"] is True


def test_marketplace_list_returns_released_versions(cloud_client):
    owner = _register_owner(cloud_client)
    headers = {"Authorization": f"Bearer {owner['access_token']}"}
    package_id = cloud_client.post(
        "/marketplace/packages",
        headers=headers,
        json={"package_type": "agent", "name": "advisor", "publisher": "rsy"},
    ).json()["id"]
    cloud_client.post(
        f"/marketplace/packages/{package_id}/versions",
        headers=headers,
        json={"version": "2.0.0", "manifest": {"entry": "agent.yaml"}, "checksum": "sha256:agent", "signature": "sig-agent"},
    )

    response = cloud_client.get("/marketplace/packages", headers=headers)

    assert response.status_code == 200
    assert response.json()["packages"][0]["name"] == "advisor"
    assert response.json()["packages"][0]["versions"][0]["version"] == "2.0.0"
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```bash
scripts/run_tests.sh tests/cloud_api/test_marketplace.py -q --tb=no
```

Expected: FAIL because marketplace router does not exist.

- [ ] **Step 3: Add schemas**

Append to `cloud_api/schemas.py`:

```python
class PackageCreateRequest(BaseModel):
    package_type: Literal["skill", "agent"]
    name: str
    publisher: str


class VersionCreateRequest(BaseModel):
    version: str
    manifest: dict[str, Any]
    checksum: str
    signature: str
```

- [ ] **Step 4: Implement marketplace router**

Create `cloud_api/routers/marketplace.py`:

```python
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import select

from cloud_api.models import MarketplacePackage, MarketplaceVersion, Subscription
from cloud_api.routers.tenants import get_principal, require_owner
from cloud_api.schemas import PackageCreateRequest, VersionCreateRequest

router = APIRouter(prefix="/marketplace", tags=["marketplace"])


@router.get("/packages")
def list_packages(request: Request):
    get_principal(request)
    session_factory = request.app.state.session_factory
    with session_factory() as session:
        packages = session.scalars(select(MarketplacePackage).order_by(MarketplacePackage.name)).all()
        result = []
        for package in packages:
            versions = session.scalars(
                select(MarketplaceVersion)
                .where(MarketplaceVersion.package_id == package.id)
                .where(MarketplaceVersion.release_status == "released")
                .order_by(MarketplaceVersion.version)
            ).all()
            result.append(
                {
                    "id": package.id,
                    "package_type": package.package_type,
                    "name": package.name,
                    "publisher": package.publisher,
                    "versions": [
                        {
                            "id": version.id,
                            "version": version.version,
                            "manifest": version.manifest,
                            "checksum": version.checksum,
                            "signature": version.signature,
                        }
                        for version in versions
                    ],
                }
            )
        return {"packages": result}


@router.post("/packages")
def create_package(payload: PackageCreateRequest, request: Request):
    principal = get_principal(request)
    require_owner(principal)
    session_factory = request.app.state.session_factory
    with session_factory() as session:
        package = MarketplacePackage(package_type=payload.package_type, name=payload.name, publisher=payload.publisher)
        session.add(package)
        session.commit()
        return {"id": package.id, "package_type": package.package_type, "name": package.name, "publisher": package.publisher}


@router.post("/packages/{package_id}/versions")
def create_version(package_id: str, payload: VersionCreateRequest, request: Request):
    principal = get_principal(request)
    require_owner(principal)
    session_factory = request.app.state.session_factory
    with session_factory() as session:
        package = session.get(MarketplacePackage, package_id)
        if package is None:
            raise HTTPException(status_code=404, detail="Package not found")
        version = MarketplaceVersion(
            package_id=package.id,
            version=payload.version,
            manifest=payload.manifest,
            checksum=payload.checksum,
            signature=payload.signature,
        )
        session.add(version)
        session.commit()
        return {"id": version.id, "version": version.version, "checksum": version.checksum}


@router.post("/versions/{version_id}/subscribe")
def subscribe(version_id: str, request: Request):
    principal = get_principal(request)
    session_factory = request.app.state.session_factory
    with session_factory() as session:
        version = session.get(MarketplaceVersion, version_id)
        if version is None:
            raise HTTPException(status_code=404, detail="Version not found")
        subscription = Subscription(organization_id=principal.organization_id, version_id=version.id, enabled=True)
        session.add(subscription)
        session.commit()
        return {"id": subscription.id, "version_id": version.id, "enabled": subscription.enabled}
```

- [ ] **Step 5: Register router**

Update `cloud_api/app.py`:

```python
from cloud_api.routers import auth, entitlements, marketplace, tenants

app.include_router(marketplace.router)
```

- [ ] **Step 6: Run tests**

Run:

```bash
scripts/run_tests.sh tests/cloud_api/test_marketplace.py -q --tb=no
```

Expected: PASS.

- [ ] **Step 7: Commit**

Run:

```bash
git add cloud_api/schemas.py cloud_api/routers/marketplace.py cloud_api/app.py tests/cloud_api/test_marketplace.py
git commit -m "feat(cloud): add marketplace subscriptions"
```

## Task 7: Implement Desktop Sync API

**Files:**

- Create: `cloud_api/routers/sync.py`
- Modify: `cloud_api/app.py`
- Test: `tests/cloud_api/test_sync.py`

- [ ] **Step 1: Write failing sync tests**

Create `tests/cloud_api/test_sync.py`:

```python
from tests.cloud_api.test_tenants import _register_owner


def test_sync_returns_tenant_scoped_desktop_contract(cloud_client):
    owner = _register_owner(cloud_client)
    headers = {"Authorization": f"Bearer {owner['access_token']}"}
    cloud_client.post(
        "/entitlements/models",
        headers=headers,
        json={"provider": "openai", "model": "gpt-5.2", "enabled": True},
    )
    cloud_client.post(
        "/entitlements/api-keys",
        headers=headers,
        json={"provider": "openai", "label": "team", "plaintext": "sk-test"},
    )
    package_id = cloud_client.post(
        "/marketplace/packages",
        headers=headers,
        json={"package_type": "skill", "name": "repair-reader", "publisher": "rsy"},
    ).json()["id"]
    version_id = cloud_client.post(
        f"/marketplace/packages/{package_id}/versions",
        headers=headers,
        json={"version": "1.0.0", "manifest": {"entry": "SKILL.md"}, "checksum": "sha256:test", "signature": "sig-test"},
    ).json()["id"]
    cloud_client.post(f"/marketplace/versions/{version_id}/subscribe", headers=headers)

    response = cloud_client.post("/sync", headers=headers, json={"desktop_version": "0.1.0"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["organization"]["slug"] == "acme"
    assert payload["models"] == [{"provider": "openai", "model": "gpt-5.2", "enabled": True, "metadata": {}}]
    assert payload["api_keys"][0]["provider"] == "openai"
    assert "plaintext" not in payload["api_keys"][0]
    assert payload["skills"][0]["name"] == "repair-reader"
    assert payload["agents"] == []
    assert payload["config"]["version"] == 1


def test_sync_requires_auth(cloud_client):
    response = cloud_client.post("/sync", json={})

    assert response.status_code == 401
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```bash
scripts/run_tests.sh tests/cloud_api/test_sync.py -q --tb=no
```

Expected: FAIL because sync router does not exist.

- [ ] **Step 3: Implement sync router**

Create `cloud_api/routers/sync.py`:

```python
from __future__ import annotations

from fastapi import APIRouter, Request
from sqlalchemy import select

from cloud_api.models import (
    ApiKeyRecord,
    MarketplacePackage,
    MarketplaceVersion,
    ModelEntitlement,
    Organization,
    RemoteConfig,
    Subscription,
)
from cloud_api.routers.tenants import get_principal

router = APIRouter(tags=["sync"])


@router.post("/sync")
def sync(request: Request):
    principal = get_principal(request)
    session_factory = request.app.state.session_factory
    with session_factory() as session:
        org = session.get(Organization, principal.organization_id)
        models = session.scalars(
            select(ModelEntitlement)
            .where(ModelEntitlement.organization_id == principal.organization_id)
            .order_by(ModelEntitlement.provider, ModelEntitlement.model)
        ).all()
        keys = session.scalars(
            select(ApiKeyRecord)
            .where(ApiKeyRecord.organization_id == principal.organization_id)
            .where(ApiKeyRecord.active.is_(True))
            .order_by(ApiKeyRecord.provider, ApiKeyRecord.label)
        ).all()
        subscriptions = session.execute(
            select(Subscription, MarketplaceVersion, MarketplacePackage)
            .join(MarketplaceVersion, MarketplaceVersion.id == Subscription.version_id)
            .join(MarketplacePackage, MarketplacePackage.id == MarketplaceVersion.package_id)
            .where(Subscription.organization_id == principal.organization_id)
            .where(Subscription.enabled.is_(True))
            .order_by(MarketplacePackage.name)
        ).all()
        remote_config = session.scalar(select(RemoteConfig).where(RemoteConfig.organization_id == principal.organization_id))

        skills = []
        agents = []
        for _subscription, version, package in subscriptions:
            item = {
                "name": package.name,
                "version": version.version,
                "manifest": version.manifest,
                "checksum": version.checksum,
                "signature": version.signature,
            }
            if package.package_type == "skill":
                skills.append(item)
            else:
                agents.append(item)

        return {
            "organization": {"id": org.id, "slug": org.slug, "name": org.name},
            "models": [
                {"provider": row.provider, "model": row.model, "enabled": row.enabled, "metadata": row.extra}
                for row in models
            ],
            "api_keys": [
                {
                    "provider": row.provider,
                    "label": row.label,
                    "ciphertext": row.ciphertext,
                    "nonce": row.nonce,
                    "key_version": row.key_version,
                    "algorithm": row.algorithm,
                }
                for row in keys
            ],
            "skills": skills,
            "agents": agents,
            "config": {
                "version": remote_config.version if remote_config else 1,
                "payload": remote_config.payload if remote_config else {},
            },
        }
```

- [ ] **Step 4: Register router**

Update `cloud_api/app.py`:

```python
from cloud_api.routers import auth, entitlements, marketplace, sync, tenants

app.include_router(sync.router)
```

- [ ] **Step 5: Run sync tests**

Run:

```bash
scripts/run_tests.sh tests/cloud_api/test_sync.py tests/cloud_api/test_entitlements.py tests/cloud_api/test_marketplace.py -q --tb=no
```

Expected: PASS.

- [ ] **Step 6: Commit**

Run:

```bash
git add cloud_api/routers/sync.py cloud_api/app.py tests/cloud_api/test_sync.py
git commit -m "feat(cloud): add desktop sync contract"
```

## Task 8: Add Docker Compose And Startup Verification

**Files:**

- Create: `docker-compose.cloud.yml`
- Modify: `tests/cloud_api/test_app.py`

- [ ] **Step 1: Add failing source-contract test for compose file and entrypoint parser**

Append to `tests/cloud_api/test_app.py`:

```python
from pathlib import Path

from cloud_api.__main__ import build_arg_parser


def test_cloud_api_entrypoint_parser_defaults():
    args = build_arg_parser().parse_args([])

    assert args.host == "127.0.0.1"
    assert args.port == 8787


def test_cloud_docker_compose_declares_postgres_service():
    text = Path("docker-compose.cloud.yml").read_text(encoding="utf-8")

    assert "postgres:" in text
    assert "CLOUD_API_DATABASE_URL" in text
    assert "5432" in text
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```bash
scripts/run_tests.sh tests/cloud_api/test_app.py -q --tb=no
```

Expected: FAIL because `docker-compose.cloud.yml` does not exist.

- [ ] **Step 3: Add Docker Compose**

Create `docker-compose.cloud.yml`:

```yaml
services:
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: hermes_cloud
      POSTGRES_PASSWORD: hermes_cloud
      POSTGRES_DB: hermes_cloud
    ports:
      - "5432:5432"
    volumes:
      - hermes_cloud_postgres:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U hermes_cloud -d hermes_cloud"]
      interval: 5s
      timeout: 5s
      retries: 10

  cloud-api:
    build: .
    depends_on:
      postgres:
        condition: service_healthy
    environment:
      CLOUD_API_DATABASE_URL: postgresql+psycopg://hermes_cloud:hermes_cloud@postgres:5432/hermes_cloud
      CLOUD_API_JWT_PRIVATE_KEY: ${CLOUD_API_JWT_PRIVATE_KEY}
      CLOUD_API_JWT_PUBLIC_KEY: ${CLOUD_API_JWT_PUBLIC_KEY}
      CLOUD_API_KEY_ENCRYPTION_SECRET: ${CLOUD_API_KEY_ENCRYPTION_SECRET}
    command: ["python", "-m", "cloud_api", "--host", "0.0.0.0", "--port", "8787"]
    ports:
      - "8787:8787"

volumes:
  hermes_cloud_postgres:
```

- [ ] **Step 4: Run tests**

Run:

```bash
scripts/run_tests.sh tests/cloud_api/test_app.py -q --tb=no
```

Expected: PASS.

- [ ] **Step 5: Commit**

Run:

```bash
git add docker-compose.cloud.yml tests/cloud_api/test_app.py
git commit -m "chore(cloud): add postgres compose setup"
```

## Task 9: Full Cloud Backend Verification

**Files:**

- No new files.
- Verify all files created in prior tasks.

- [ ] **Step 1: Run cloud API test suite**

Run:

```bash
scripts/run_tests.sh tests/cloud_api -q --tb=no
```

Expected: PASS.

- [ ] **Step 2: Run related existing desktop/local API tests**

Run:

```bash
scripts/run_tests.sh tests/test_local_api.py tests/test_local_api_main.py tests/test_migration.py tests/test_hermes_constants.py -q --tb=no
```

Expected: PASS.

- [ ] **Step 3: Confirm no core agent files were modified**

Run:

```bash
git diff --name-only -- agent/ run_agent.py
```

Expected: no output.

- [ ] **Step 4: Commit any final fixes**

When the previous steps require fixes, commit only those fixes:

```bash
git add cloud_api tests/cloud_api pyproject.toml uv.lock alembic.ini alembic docker-compose.cloud.yml
git commit -m "test(cloud): verify cloud backend integration"
```

When there are no fixes, do not create an empty commit.

## Self-Review

- Spec coverage: this plan covers the independent `cloud_api/` package, FastAPI factory, `python -m cloud_api`, SQLAlchemy models, Alembic migration, PostgreSQL compose file, RS256 JWT helpers, tenant roles, model entitlements, encrypted API-key records, marketplace subscriptions, and `/sync`.
- Scope kept out: cloud frontend, desktop packaging, package zip uploads, billing, real OAuth login, hardware-backed device keys, and any conversation upload path.
- Dependency coverage: Task 1 explicitly adds SQLAlchemy, Alembic, PostgreSQL driver, `email-validator` for Pydantic `EmailStr`, and `cryptography` for direct Fernet/RSA test imports.
- Verification policy: all pytest runs use `scripts/run_tests.sh`; dependency changes use `uv lock`.
