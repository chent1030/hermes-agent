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
