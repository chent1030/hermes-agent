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
