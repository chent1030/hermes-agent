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
            refresh_token_ttl_seconds=int(
                os.getenv("CLOUD_API_REFRESH_TOKEN_TTL_SECONDS", str(60 * 60 * 24 * 30))
            ),
        )
