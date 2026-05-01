from pathlib import Path


def test_cloud_admin_is_independent_next_app():
    package = Path("cloud_admin/package.json").read_text(encoding="utf-8")

    assert '"name": "hermes-cloud-admin"' in package
    assert '"next"' in package
    assert '"dev": "next dev"' in package


def test_cloud_admin_uses_cloud_api_client_not_desktop_web():
    client = Path("cloud_admin/lib/api.ts").read_text(encoding="utf-8")

    assert "NEXT_PUBLIC_CLOUD_API_URL" in client
    assert "http://127.0.0.1:8787" in client
    assert "Authorization" in client
    assert "local_api" not in client


def test_cloud_admin_has_required_app_router_pages():
    expected_pages = [
        "cloud_admin/app/login/page.tsx",
        "cloud_admin/app/register/page.tsx",
        "cloud_admin/app/dashboard/page.tsx",
        "cloud_admin/app/members/page.tsx",
        "cloud_admin/app/models/page.tsx",
        "cloud_admin/app/marketplace/page.tsx",
        "cloud_admin/app/sync/page.tsx",
    ]

    for page in expected_pages:
        assert Path(page).exists(), page


def test_cloud_admin_layout_declares_standalone_cloud_console():
    layout = Path("cloud_admin/app/layout.tsx").read_text(encoding="utf-8")

    assert "Hermes Cloud Admin" in layout
    assert "独立部署" in layout
