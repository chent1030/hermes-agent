from __future__ import annotations

from sqlalchemy.orm import Session

from cloud_api.config import CloudAPISettings
from cloud_api.models import ApiKeyRecord, ModelEntitlement
from cloud_api.repositories.entitlements import EntitlementRepository
from cloud_api.security import encrypt_api_key


class EntitlementService:
    def __init__(self, *, session: Session, settings: CloudAPISettings) -> None:
        self._session = session
        self._settings = settings
        self._repo = EntitlementRepository(session)

    def list_models(self, *, organization_id: str) -> list[dict[str, object]]:
        return [
            {"provider": row.provider, "model": row.model, "enabled": row.enabled, "metadata": row.extra}
            for row in self._repo.list_models(organization_id)
        ]

    def create_model_entitlement(
        self,
        *,
        organization_id: str,
        provider: str,
        model: str,
        enabled: bool,
        metadata: dict,
    ) -> dict[str, object]:
        row = ModelEntitlement(
            organization_id=organization_id,
            provider=provider,
            model=model,
            enabled=enabled,
            extra=metadata,
        )
        self._session.add(row)
        self._session.commit()
        return {"provider": row.provider, "model": row.model, "enabled": row.enabled, "metadata": row.extra}

    def create_api_key_record(
        self,
        *,
        organization_id: str,
        provider: str,
        label: str,
        plaintext: str,
    ) -> dict[str, object]:
        envelope = encrypt_api_key(plaintext, secret=self._settings.key_encryption_secret)
        row = ApiKeyRecord(
            organization_id=organization_id,
            provider=provider,
            label=label,
            ciphertext=envelope["ciphertext"],
            nonce=envelope["nonce"],
            key_version=envelope["key_version"],
            algorithm=envelope["algorithm"],
        )
        self._session.add(row)
        self._session.commit()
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
