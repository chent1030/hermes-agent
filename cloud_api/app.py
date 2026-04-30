from __future__ import annotations

from fastapi import FastAPI
from sqlalchemy.orm import Session, sessionmaker

from cloud_api.config import CloudAPISettings
from cloud_api.database import create_session_factory
from cloud_api.routers import auth, entitlements, marketplace, sync, tenants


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
    app.include_router(auth.router)
    app.include_router(entitlements.router)
    app.include_router(marketplace.router)
    app.include_router(sync.router)
    app.include_router(tenants.router)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "hermes-cloud-api"}

    return app
