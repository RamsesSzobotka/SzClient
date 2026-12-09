import json
import os
from pathlib import Path

import pytest
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session as DbSession

from Main import app
from core.db.models import Chat, User, WorkspaceChange
from services import WorkspaceService
from services.WorkspaceService import (
    MAX_WORKSPACE_FILE_BYTES,
    write_workspace_file,
)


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


def test_file_exclusions_are_cached_until_config_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config_path = tmp_path / "config.json"
    config_path.write_text(
        json.dumps({"indexing": {"exclude_directories": ["a"]}}), encoding="utf-8"
    )
    monkeypatch.setattr(WorkspaceService, "CONFIG_PATH", config_path)
    monkeypatch.setattr(WorkspaceService, "_exclusions_cache", None)
    calls = 0
    original_load = WorkspaceService.load_public_config

    def counting_load(path=None):
        nonlocal calls
        calls += 1
        return original_load(path or config_path)

    monkeypatch.setattr(WorkspaceService, "load_public_config", counting_load)

    assert WorkspaceService._file_exclusions()["directories"] == {"a"}
    assert WorkspaceService._file_exclusions()["directories"] == {"a"}
    assert calls == 1

    modified_ns = config_path.stat().st_mtime_ns
    config_path.write_text(
        json.dumps({"indexing": {"exclude_directories": ["b"]}}), encoding="utf-8"
    )
    stat = config_path.stat()
    os.utime(config_path, ns=(stat.st_atime_ns, modified_ns + 1_000_000_000))

    assert WorkspaceService._file_exclusions()["directories"] == {"b"}
    assert calls == 2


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


def test_workspace_file_operations_record_atomic_diffs(client, tmp_path: Path) -> None:
    _register(client)
    root = tmp_path / "project"
    root.mkdir()
    created = client.post("/workspaces", json={"name": "Project", "path": str(root)})
    workspace_id = created.json()["id"]

    directory = client.post(
        f"/workspaces/{workspace_id}/directories", json={"path": "src"}
    )
    assert directory.status_code == 201
    assert directory.json()["path"] == "src"

    written = client.put(
        f"/workspaces/{workspace_id}/file",
        json={"path": "src/main.py", "content": "print('one')"},
    )
    assert written.status_code == 200
    assert (root / "src" / "main.py").read_text(encoding="utf-8") == "print('one')"

    edited = client.patch(
        f"/workspaces/{workspace_id}/file",
        json={
            "path": "src/main.py",
            "old_text": "one",
            "new_text": "two",
        },
    )
    assert edited.status_code == 200
    assert edited.json()["content"] == "print('two')"
    assert (root / "src" / "main.py").read_text(encoding="utf-8") == "print('two')"

    read = client.get(
        f"/workspaces/{workspace_id}/file", params={"path": "src/main.py"}
    )
    assert read.status_code == 200
    assert read.json()["content"] == "print('two')"

    deleted = client.delete(
        f"/workspaces/{workspace_id}/file", params={"path": "src/main.py"}
    )
    assert deleted.status_code == 204
    assert not (root / "src" / "main.py").exists()

    changes = client.get(f"/workspaces/{workspace_id}/changes")
    assert changes.status_code == 200
    assert [change["action"] for change in changes.json()] == [
        "delete",
        "edit",
        "write",
        "create_directory",
    ]
    assert "--- a/src/main.py" in changes.json()[1]["diff"]
    assert "-print('one')" in changes.json()[1]["diff"]
    assert "+print('two')" in changes.json()[1]["diff"]
    assert "\\ No newline at end of file" in changes.json()[1]["diff"]
    assert changes.json()[-1]["diff"] is None


def test_workspace_file_operations_reject_unsafe_and_excluded_paths(
    client, tmp_path: Path
) -> None:
    _register(client)
    root = tmp_path / "project"
    (root / ".git").mkdir(parents=True)
    (root / "node_modules").mkdir()
    (root / "src").mkdir()
    (root / ".env").write_text("API_KEY=secret Needle", encoding="utf-8")
    (root / ".ENV.local").write_text("UPPERCASE_SECRET Needle", encoding="utf-8")
    (root / "src" / "main.py").write_text("Needle in source\n", encoding="utf-8")
    (root / "src" / "other.py").write_text("Another Needle\n", encoding="utf-8")
    (root / "node_modules" / "dep.js").write_text("Needle in dependency\n", encoding="utf-8")
    (root / ".git" / "config").write_text("Needle in git metadata\n", encoding="utf-8")
    created = client.post("/workspaces", json={"name": "Project", "path": str(root)})
    workspace_id = created.json()["id"]

    files = client.get(f"/workspaces/{workspace_id}/files")
    assert files.status_code == 200
    assert {entry["name"] for entry in files.json()} == {"src"}
    tree = client.get(f"/workspaces/{workspace_id}/tree")
    assert tree.status_code == 200
    assert {entry["name"] for entry in tree.json()} == {"src"}

    for method, url, kwargs in (
        ("get", f"/workspaces/{workspace_id}/file", {"params": {"path": ".env"}}),
        (
            "put",
            f"/workspaces/{workspace_id}/file",
            {"json": {"path": ".env", "content": "changed"}},
        ),
        (
            "delete",
            f"/workspaces/{workspace_id}/file",
            {"params": {"path": ".env"}},
        ),
        (
            "get",
            f"/workspaces/{workspace_id}/file",
            {"params": {"path": "../outside.txt"}},
        ),
    ):
        response = getattr(client, method)(url, **kwargs)
        assert response.status_code == 400

    search = client.get(
        f"/workspaces/{workspace_id}/search", params={"query": "Needle"}
    )
    assert search.status_code == 200
    assert search.json()["results"] == [
        {
            "path": "src/main.py",
            "match_type": "content",
            "line_number": 1,
            "line": "Needle in source",
        },
        {
            "path": "src/other.py",
            "match_type": "content",
            "line_number": 1,
            "line": "Another Needle",
        },
    ]
    limited_search = client.get(
        f"/workspaces/{workspace_id}/search",
        params={"query": "Needle", "limit": 1},
    )
    assert limited_search.json()["results"] == search.json()["results"][:1]
    assert limited_search.json()["truncated"] is True

    name_search = client.get(
        f"/workspaces/{workspace_id}/search",
        params={"query": "MAIN.PY", "mode": "name"},
    )
    assert name_search.json()["results"] == [
        {
            "path": "src/main.py",
            "match_type": "name",
            "line_number": None,
            "line": None,
        }
    ]


def test_workspace_write_restores_file_if_history_commit_fails(
    client, tmp_path: Path, monkeypatch
) -> None:
    _register(client)
    root = tmp_path / "project"
    root.mkdir()
    file_path = root / "notes.txt"
    file_path.write_text("before\n", encoding="utf-8")
    created = client.post("/workspaces", json={"name": "Project", "path": str(root)})
    workspace_id = created.json()["id"]

    def fail_commit(self) -> None:
        raise SQLAlchemyError("forced commit failure")

    with monkeypatch.context() as patch:
        patch.setattr(DbSession, "commit", fail_commit)
        response = client.put(
            f"/workspaces/{workspace_id}/file",
            json={"path": "notes.txt", "content": "after\n"},
        )

    assert response.status_code == 500
    assert file_path.read_text(encoding="utf-8") == "before\n"
    with app.state.testing_session() as db:
        assert db.query(WorkspaceChange).count() == 0


def test_workspace_change_records_chat_id_when_given(client, tmp_path: Path) -> None:
    _register(client)
    root = tmp_path / "project"
    root.mkdir()
    created = client.post("/workspaces", json={"name": "Project", "path": str(root)})
    workspace_id = created.json()["id"]

    with app.state.testing_session() as db:
        user = db.query(User).first()
        assert user is not None
        chat = Chat(user_id=user.id, title="Chat")
        db.add(chat)
        db.flush()

        write_workspace_file(
            db, workspace_id, "notes.txt", "hola", chat_id=chat.id
        )

        change = db.query(WorkspaceChange).one()
        assert change.chat_id == chat.id
        assert change.path == "notes.txt"


def test_workspace_changes_can_be_filtered_by_chat(client, tmp_path: Path) -> None:
    _register(client)
    root = tmp_path / "project"
    root.mkdir()
    created = client.post("/workspaces", json={"name": "Project", "path": str(root)})
    workspace_id = created.json()["id"]

    with app.state.testing_session() as db:
        user = db.query(User).first()
        assert user is not None
        first_chat = Chat(user_id=user.id, title="Primer chat")
        second_chat = Chat(user_id=user.id, title="Segundo chat")
        db.add_all([first_chat, second_chat])
        db.flush()
        first_chat_id = first_chat.id
        second_chat_id = second_chat.id

        write_workspace_file(
            db, workspace_id, "first.txt", "uno", chat_id=first_chat_id
        )
        write_workspace_file(
            db, workspace_id, "second.txt", "dos", chat_id=second_chat_id
        )

    filtered = client.get(
        f"/workspaces/{workspace_id}/changes", params={"chat_id": first_chat_id}
    )
    assert filtered.status_code == 200
    assert [change["path"] for change in filtered.json()] == ["first.txt"]

    all_changes = client.get(f"/workspaces/{workspace_id}/changes")
    assert all_changes.status_code == 200
    assert sorted(change["path"] for change in all_changes.json()) == [
        "first.txt",
        "second.txt",
    ]


def test_workspace_content_search_skips_files_over_the_size_limit(
    client, tmp_path: Path
) -> None:
    _register(client)
    root = tmp_path / "project"
    root.mkdir()
    (root / "small.txt").write_text("Needle pequeño\n", encoding="utf-8")
    (root / "big.txt").write_text(
        "Needle " + "x" * MAX_WORKSPACE_FILE_BYTES, encoding="utf-8"
    )
    created = client.post("/workspaces", json={"name": "Project", "path": str(root)})
    workspace_id = created.json()["id"]

    response = client.get(
        f"/workspaces/{workspace_id}/search", params={"query": "Needle"}
    )

    assert response.status_code == 200
    assert [result["path"] for result in response.json()["results"]] == [
        "small.txt"
    ]


def test_workspace_browse_lists_only_directories(client, tmp_path: Path) -> None:
    _register(client)
    (tmp_path / "Beta").mkdir()
    (tmp_path / "alpha").mkdir()
    (tmp_path / "notes.txt").write_text("hola", encoding="utf-8")

    response = client.get("/workspaces/browse", params={"path": str(tmp_path)})

    assert response.status_code == 200
    body = response.json()
    resolved = tmp_path.resolve()
    assert body["path"] == str(resolved)
    assert body["parent"] == str(resolved.parent)
    assert body["roots"]
    assert body["directories"] == [
        {"name": "alpha", "path": str(resolved / "alpha")},
        {"name": "Beta", "path": str(resolved / "Beta")},
    ]


def test_workspace_browse_rejects_missing_path(client, tmp_path: Path) -> None:
    _register(client)

    response = client.get(
        "/workspaces/browse", params={"path": str(tmp_path / "missing")}
    )

    assert response.status_code == 400


def test_workspace_create_can_create_missing_folder(
    client, tmp_path: Path
) -> None:
    _register(client)
    target = tmp_path / "new" / "project"

    response = client.post(
        "/workspaces",
        json={"name": "New", "path": str(target), "create_missing": True},
    )

    assert response.status_code == 201
    assert target.is_dir()
    assert response.json()["path"] == os.path.normcase(str(target.resolve()))


def test_workspace_create_rejects_missing_folder_without_flag(
    client, tmp_path: Path
) -> None:
    _register(client)
    target = tmp_path / "missing"

    response = client.post(
        "/workspaces", json={"name": "Missing", "path": str(target)}
    )

    assert response.status_code == 400
    assert not target.exists()


def test_workspace_reveal_opens_the_folder(
    client, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _register(client)
    root = tmp_path / "project"
    root.mkdir()
    created = client.post("/workspaces", json={"name": "Project", "path": str(root)})
    workspace_id = created.json()["id"]
    calls: list[list[str]] = []

    def fake_popen(args, **kwargs):
        calls.append(list(args))
        return None

    monkeypatch.setattr(WorkspaceService.subprocess, "Popen", fake_popen)

    response = client.post(f"/workspaces/{workspace_id}/reveal")

    assert response.status_code == 204
    assert len(calls) == 1
    assert os.path.normcase(calls[0][-1]) == os.path.normcase(
        str(root.resolve())
    )


def test_workspace_reveal_rejects_missing_workspace(client) -> None:
    _register(client)

    response = client.post("/workspaces/does-not-exist/reveal")

    assert response.status_code == 404


def _workspace_with_chat(client, root: Path) -> tuple[str, str]:
    created = client.post("/workspaces", json={"name": "Project", "path": str(root)})
    workspace_id = created.json()["id"]
    with app.state.testing_session() as db:
        user = db.query(User).first()
        assert user is not None
        chat = Chat(user_id=user.id, title="Chat")
        db.add(chat)
        db.commit()
        chat_id = chat.id
    return workspace_id, chat_id


def test_workspace_change_records_before_content(client, tmp_path: Path) -> None:
    _register(client)
    root = tmp_path / "project"
    root.mkdir()
    (root / "notes.txt").write_text("original", encoding="utf-8")
    workspace_id, chat_id = _workspace_with_chat(client, root)

    with app.state.testing_session() as db:
        write_workspace_file(db, workspace_id, "notes.txt", "updated", chat_id=chat_id)
        write_workspace_file(db, workspace_id, "new.txt", "nuevo", chat_id=chat_id)

    with app.state.testing_session() as db:
        changes = db.query(WorkspaceChange).order_by(WorkspaceChange.id).all()
        assert [change.before_content for change in changes] == ["original", None]
        assert all(change.kept is False for change in changes)


def test_revert_workspace_change_restores_file(client, tmp_path: Path) -> None:
    _register(client)
    root = tmp_path / "project"
    root.mkdir()
    (root / "notes.txt").write_text("original", encoding="utf-8")
    workspace_id, chat_id = _workspace_with_chat(client, root)

    with app.state.testing_session() as db:
        write_workspace_file(db, workspace_id, "notes.txt", "second", chat_id=chat_id)
        write_workspace_file(db, workspace_id, "notes.txt", "third", chat_id=chat_id)

    response = client.post(
        f"/workspaces/{workspace_id}/changes/revert",
        json={"chat_id": chat_id, "path": "notes.txt"},
    )

    assert response.status_code == 200
    assert response.json()["updated"] == 2
    assert (root / "notes.txt").read_text(encoding="utf-8") == "original"
    changes = client.get(
        f"/workspaces/{workspace_id}/changes", params={"chat_id": chat_id}
    )
    assert changes.json() == []


def test_revert_all_restores_every_file(client, tmp_path: Path) -> None:
    _register(client)
    root = tmp_path / "project"
    root.mkdir()
    (root / "a.txt").write_text("A", encoding="utf-8")
    (root / "b.txt").write_text("B", encoding="utf-8")
    workspace_id, chat_id = _workspace_with_chat(client, root)

    with app.state.testing_session() as db:
        write_workspace_file(db, workspace_id, "a.txt", "A2", chat_id=chat_id)
        write_workspace_file(db, workspace_id, "b.txt", "B2", chat_id=chat_id)

    response = client.post(
        f"/workspaces/{workspace_id}/changes/revert",
        json={"chat_id": chat_id},
    )

    assert response.status_code == 200
    assert (root / "a.txt").read_text(encoding="utf-8") == "A"
    assert (root / "b.txt").read_text(encoding="utf-8") == "B"
    assert client.get(
        f"/workspaces/{workspace_id}/changes", params={"chat_id": chat_id}
    ).json() == []


def test_revert_of_created_file_deletes_it(client, tmp_path: Path) -> None:
    _register(client)
    root = tmp_path / "project"
    root.mkdir()
    workspace_id, chat_id = _workspace_with_chat(client, root)

    with app.state.testing_session() as db:
        write_workspace_file(db, workspace_id, "created.txt", "hola", chat_id=chat_id)

    response = client.post(
        f"/workspaces/{workspace_id}/changes/revert",
        json={"chat_id": chat_id, "path": "created.txt"},
    )

    assert response.status_code == 200
    assert not (root / "created.txt").exists()


def test_keep_workspace_changes_hides_them_and_blocks_revert(
    client, tmp_path: Path
) -> None:
    _register(client)
    root = tmp_path / "project"
    root.mkdir()
    (root / "notes.txt").write_text("original", encoding="utf-8")
    workspace_id, chat_id = _workspace_with_chat(client, root)

    with app.state.testing_session() as db:
        write_workspace_file(db, workspace_id, "notes.txt", "updated", chat_id=chat_id)

    kept = client.post(
        f"/workspaces/{workspace_id}/changes/keep",
        json={"chat_id": chat_id},
    )
    assert kept.status_code == 200
    assert kept.json()["updated"] == 1
    assert client.get(
        f"/workspaces/{workspace_id}/changes", params={"chat_id": chat_id}
    ).json() == []

    reverted = client.post(
        f"/workspaces/{workspace_id}/changes/revert",
        json={"chat_id": chat_id},
    )
    assert reverted.status_code == 404
    assert (root / "notes.txt").read_text(encoding="utf-8") == "updated"


def test_revert_workspace_change_rejects_path_traversal(
    client, tmp_path: Path
) -> None:
    _register(client)
    root = tmp_path / "project"
    root.mkdir()
    workspace_id, chat_id = _workspace_with_chat(client, root)

    response = client.post(
        f"/workspaces/{workspace_id}/changes/revert",
        json={"chat_id": chat_id, "path": "../outside.txt"},
    )

    assert response.status_code == 400
