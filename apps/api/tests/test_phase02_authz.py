import psycopg
from fastapi.testclient import TestClient

from app.authz.catalog import (
    PERMISSION_DESCRIPTIONS,
    ROLE_CATALOG,
    ROLE_PERMISSIONS,
    PermissionKey,
)
from tests.conftest import DATABASE_SYNC_URL, Tenant


def test_database_rbac_catalog_matches_application_catalog(
    client: TestClient,
) -> None:
    with psycopg.connect(DATABASE_SYNC_URL) as connection:
        roles = {
            (key, name, description, rank)
            for key, name, description, rank in connection.execute(
                "SELECT key, name, description, rank FROM roles"
            )
        }
        permissions = {
            (key, description)
            for key, description in connection.execute(
                "SELECT key, description FROM permissions"
            )
        }
        role_permissions = set(
            connection.execute("SELECT role_key, permission_key FROM role_permissions")
        )

    expected_roles = {
        (
            role.value,
            definition["name"],
            definition["description"],
            definition["rank"],
        )
        for role, definition in ROLE_CATALOG.items()
    }
    expected_permissions = {
        (permission.value, description)
        for permission, description in PERMISSION_DESCRIPTIONS.items()
    }
    expected_role_permissions = {
        (role.value, permission.value)
        for role, permission_set in ROLE_PERMISSIONS.items()
        for permission in permission_set
    }
    assert roles == expected_roles
    assert permissions == expected_permissions
    assert role_permissions == expected_role_permissions
    assert {permission.value for permission in PermissionKey} == {
        key for key, _description in permissions
    }


def test_roles_endpoint_requires_session_and_reads_database_catalog(
    client: TestClient,
    session_client: TestClient,
    tenant_factory,
) -> None:
    tenant: Tenant = tenant_factory("role-reader@example.test", "role-reader")
    development_response = client.get(
        "/api/v1/roles",
        headers={"X-Narrato-Dev-User": tenant.email},
    )
    assert development_response.status_code == 409
    assert development_response.json()["error"]["code"] == "session_required"

    registration = session_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Role Reader",
            "email": "role-session-reader@example.test",
            "password": "correct-horse-battery",
            "accept_terms": True,
            "organization": {
                "name": "Role Catalog Studio",
                "organization_type": "independent_studio",
            },
        },
    )
    response = session_client.get(
        "/api/v1/roles",
        headers={"Authorization": f"Bearer {registration.json()['session_token']}"},
    )
    assert response.status_code == 200
    assert {role["key"] for role in response.json()} == {
        role.value for role in ROLE_CATALOG
    }


def test_workspace_membership_hides_unassigned_workspace(
    client: TestClient,
    tenant_factory,
) -> None:
    tenant: Tenant = tenant_factory("writer@example.test", "writer-studio", "editor")
    with psycopg.connect(DATABASE_SYNC_URL) as connection:
        workspace_id = connection.execute(
            """
            INSERT INTO workspaces (organization_id, name, slug, is_default)
            VALUES (%s, 'Private Workspace', 'private', false)
            RETURNING id
            """,
            (tenant.organization_id,),
        ).fetchone()[0]
    response = client.get(
        f"/api/v1/workspaces/{workspace_id}/universes",
        headers={"X-Narrato-Dev-User": tenant.email},
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "workspace_not_found"


def test_viewer_cannot_read_activity(
    client: TestClient,
    tenant_factory,
) -> None:
    tenant: Tenant = tenant_factory("viewer@example.test", "viewer-studio", "viewer")
    response = client.get(
        f"/api/v1/workspaces/{tenant.workspace_id}/activity",
        headers={"X-Narrato-Dev-User": tenant.email},
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "permission_denied"


def test_viewer_can_read_but_cannot_create_universes(
    client: TestClient,
    tenant_factory,
) -> None:
    owner: Tenant = tenant_factory("owner@example.test", "owner-studio", "owner")
    viewer: Tenant = tenant_factory("viewer@example.test", "viewer-studio", "viewer")
    with psycopg.connect(DATABASE_SYNC_URL) as connection:
        connection.execute(
            """
            INSERT INTO organization_memberships (organization_id, user_id, role)
            VALUES (%s, %s, 'viewer')
            """,
            (owner.organization_id, viewer.user_id),
        )
        connection.execute(
            """
            INSERT INTO workspace_memberships (workspace_id, organization_id, user_id)
            VALUES (%s, %s, %s)
            """,
            (owner.workspace_id, owner.organization_id, viewer.user_id),
        )
    headers = {"X-Narrato-Dev-User": viewer.email}
    read = client.get(
        f"/api/v1/workspaces/{owner.workspace_id}/universes",
        headers=headers,
    )
    assert read.status_code == 200
    created = client.post(
        f"/api/v1/workspaces/{owner.workspace_id}/universes",
        headers=headers,
        json={
            "name": "Viewer Should Not Create",
            "genre": "fantasy",
            "universe_type": "original",
            "primary_language": "en",
        },
    )
    assert created.status_code == 403
    assert created.json()["error"]["code"] == "permission_denied"
