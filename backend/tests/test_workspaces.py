from pathlib import Path

import pytest


def _register(client) -> None:
    response = client.post(
        "/auth/register",
        json={
            "username": "alice",
            "email": "alice@example.test",
            "password": "a-strong-password",
        },
    )
    assert response.status_code == 201


def test_workspace_lifecycle_preserves_files_when_deleted(client, tmp_path: Path) -> None:
    _register(client)
    root = tmp_path / "project"
    (root / "src").mkdir(parents=True)
    (root / "src" / "main.py").write_text("print('ok')", encoding="utf-8")

    created = client.post(
        "/workspaces",
        json={"name": "Project", "path": str(root), "description": "Test"},
    )
    assert created.status_code == 201
    workspace_id = created.json()["id"]

    opened = client.post(f"/workspaces/{workspace_id}/open")
    assert opened.status_code == 200
    assert client.get("/workspaces/active").json()["id"] == workspace_id
    tree = client.get(f"/workspaces/{workspace_id}/tree")
    assert tree.json() == [{"name": "src", "path": "src", "type": "directory"}]
    nested_tree = client.get(f"/workspaces/{workspace_id}/tree", params={"path": "src"})
    assert nested_tree.json() == [
        {"name": "main.py", "path": "src/main.py", "type": "file"}
    ]

    deleted = client.delete(f"/workspaces/{workspace_id}")
    assert deleted.status_code == 204
    assert (root / "src" / "main.py").read_text(encoding="utf-8") == "print('ok')"
    assert client.get("/workspaces/active").json() is None


def test_workspace_rejects_traversal_and_absolute_paths(client, tmp_path: Path) -> None:
    _register(client)
    root = tmp_path / "project"
    outside = tmp_path / "outside"
    root.mkdir()
    outside.mkdir()
    (outside / "secret.txt").write_text("secret", encoding="utf-8")

    created = client.post("/workspaces", json={"name": "Project", "path": str(root)})
    workspace_id = created.json()["id"]

    for path in ("../outside", str(outside), r"\Windows\system.ini"):
        response = client.get(
            f"/workspaces/{workspace_id}/tree",
            params={"path": path},
        )
        assert response.status_code == 400


def test_workspace_does_not_follow_outgoing_symlink(client, tmp_path: Path) -> None:
    _register(client)
    root = tmp_path / "project"
    outside = tmp_path / "outside"
    root.mkdir()
    outside.mkdir()
    (outside / "secret.txt").write_text("secret", encoding="utf-8")
    try:
        (root / "escape").symlink_to(outside, target_is_directory=True)
    except OSError as error:
        pytest.skip(f"Symlink creation is not available: {error}")

    created = client.post("/workspaces", json={"name": "Project", "path": str(root)})
    workspace_id = created.json()["id"]

    response = client.get(
        f"/workspaces/{workspace_id}/tree",
        params={"path": "escape"},
    )

    assert response.status_code == 400
    (root / "escape").unlink()
    root.rmdir()
    root.symlink_to(outside, target_is_directory=True)

    replaced_root_response = client.get(f"/workspaces/{workspace_id}/tree")
    assert replaced_root_response.status_code == 400


def test_workspace_can_reconnect_after_folder_moves(client, tmp_path: Path) -> None:
    _register(client)
    old_path = tmp_path / "old"
    new_path = tmp_path / "moved"
    old_path.mkdir()
    created = client.post(
        "/workspaces", json={"name": "Project", "path": str(old_path)}
    )
    workspace_id = created.json()["id"]
    old_path.rmdir()
    new_path.mkdir()

    response = client.post(
        f"/workspaces/{workspace_id}/reconnect",
        json={"path": str(new_path)},
    )

    assert response.status_code == 200
    assert response.json()["path"] == str(new_path).lower()
    assert response.json()["available"] is True
