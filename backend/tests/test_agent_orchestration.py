import asyncio
import json
from pathlib import Path

import pytest
from core.db.models import (
    AgentRun,
    AuthorizationRequest,
    Chat,
    Message,
    User,
    Workspace,
)
from models.ChatModel import ChatStreamRequest
from providers.base import GenerationChunk, ModelProvider, ProviderModel
from providers.registry import ProviderRegistry
from services.ChatService import stream_chat
from sqlalchemy import select


class ScriptedProvider(ModelProvider):
    provider_id = "scripted"
    provider_type = "local"

    def __init__(self, scripts: list[list[GenerationChunk]]) -> None:
        self.scripts = scripts
        self.calls: list[tuple[list, object]] = []

    async def list_models(self) -> list[ProviderModel]:
        return []

    async def generate_stream(
        self, model, messages, *, num_ctx=None, think=None, tools=None
    ):
        self.calls.append((list(messages), tools))
        for chunk in self.scripts[len(self.calls) - 1]:
            yield chunk

    async def embed(self, model, inputs):
        return []


def _register(client) -> User:
    response = client.post(
        "/auth/register",
        json={
            "username": "agent-user",
            "email": "agent-user@example.test",
            "password": "a-strong-password",
        },
    )
    assert response.status_code == 201
    with client.app.state.testing_session() as db:
        return db.scalar(select(User))


def _create_agent(
    client,
    *,
    name: str,
    agent_type: str,
    allowed_tools: list[str],
    prompt: str,
) -> dict:
    response = client.post(
        "/agents",
        json={
            "name": name,
            "description": f"{name} agent",
            "specialty": None,
            "system_prompt": prompt,
            "allowed_tools": allowed_tools,
            "agent_type": agent_type,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _chat(client, user_id: int, workspace_id: str | None = None) -> str:
    with client.app.state.testing_session() as db:
        chat = Chat(user_id=user_id, title="Orquestación", workspace_id=workspace_id)
        db.add(chat)
        db.commit()
        return chat.id


def _collect(
    client, user_id: int, chat_id: str, payload: ChatStreamRequest
) -> list[str]:
    async def collect() -> list[str]:
        with client.app.state.testing_session() as db:
            return [
                event
                async for event in stream_chat(
                    db,
                    db.get(User, user_id),
                    db.get(Chat, chat_id),
                    payload,
                    lambda: asyncio.sleep(0, result=False),
                )
            ]

    return asyncio.run(collect())


@pytest.fixture
def prompt_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "agent-prompts"
    monkeypatch.setattr("services.AgentService._prompts_root", lambda: root)
    return root


def test_plan_cannot_write_even_if_configuration_grants_all_tools(
    client, prompt_directory, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    user = _register(client)
    agent = _create_agent(
        client,
        name="Plan",
        agent_type="main",
        allowed_tools=["*"],
        prompt="Analyze and plan.",
    )
    permissions = client.get("/agent-permissions")
    assert permissions.status_code == 200
    plan_permissions = next(
        item for item in permissions.json()["agents"] if item["agent_id"] == agent["id"]
    )
    assert plan_permissions["allowed_tools"] == ["*"]
    workspace_path = tmp_path / "workspace"
    workspace_path.mkdir()
    with client.app.state.testing_session() as db:
        workspace = Workspace(name="Project", path=str(workspace_path))
        db.add(workspace)
        db.commit()
        workspace_id = workspace.id
    chat_id = _chat(client, user.id, workspace_id)
    provider = ScriptedProvider(
        [
            [
                GenerationChunk(
                    kind="tool_call",
                    tool_call_index=0,
                    tool_call_id="call-write",
                    tool_name="write_file",
                    content='{"path":"forbidden.txt","content":"not allowed"}',
                )
            ],
            [GenerationChunk(kind="token", content="No modifiqué archivos.")],
        ]
    )
    monkeypatch.setattr(
        "services.ChatService.build_provider_registry",
        lambda db, user_id: ProviderRegistry([provider]),
    )

    events = _collect(
        client,
        user.id,
        chat_id,
        ChatStreamRequest(
            content="Crea forbidden.txt",
            model="scripted:model",
            agent_id=agent["id"],
        ),
    )

    assert not (workspace_path / "forbidden.txt").exists()
    assert any(event.startswith("event: fin") for event in events)
    assert "write_file" not in [
        tool["function"]["name"] for tool in provider.calls[0][1]
    ]
    with client.app.state.testing_session() as db:
        run = db.scalar(select(AgentRun).where(AgentRun.chat_id == chat_id))
        assert run is not None
        assert run.status == "completed"
        tool_message = db.scalar(
            select(Message).where(
                Message.chat_id == chat_id,
                Message.role == "tool",
            )
        )
        assert tool_message is not None
        assert tool_message.metadata_json["result"] == "denied"


def test_main_agent_delegates_to_specialized_child_and_runs_are_queryable(
    client, prompt_directory, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = _register(client)
    main = _create_agent(
        client,
        name="Build",
        agent_type="main",
        allowed_tools=["delegate_task"],
        prompt="Build.",
    )
    specialist = _create_agent(
        client,
        name="Reviewer",
        agent_type="specialized",
        allowed_tools=["read_file"],
        prompt="Review.",
    )
    chat_id = _chat(client, user.id)
    provider = ScriptedProvider(
        [
            [
                GenerationChunk(
                    kind="tool_call",
                    tool_call_index=0,
                    tool_call_id="call-delegate",
                    tool_name="delegate_task",
                    content=json.dumps(
                        {
                            "agent_id": specialist["id"],
                            "task": "Review the proposed change.",
                            "context": "Only inspect the diff.",
                        }
                    ),
                )
            ],
            [GenerationChunk(kind="token", content="The review found no issues.")],
            [GenerationChunk(kind="token", content="Review complete.")],
        ]
    )
    monkeypatch.setattr(
        "services.ChatService.build_provider_registry",
        lambda db, user_id: ProviderRegistry([provider]),
    )

    events = _collect(
        client,
        user.id,
        chat_id,
        ChatStreamRequest(
            content="Implement and review.",
            model="scripted:model",
            agent_id=main["id"],
        ),
    )

    assert any(event.startswith("event: agent_run") for event in events)
    assert any(event.startswith("event: fin") for event in events)
    with client.app.state.testing_session() as db:
        runs = list(
            db.scalars(
                select(AgentRun)
                .where(AgentRun.chat_id == chat_id)
                .order_by(AgentRun.started_at, AgentRun.id)
            )
        )
        assert len(runs) == 2
        parent = next(run for run in runs if run.parent_run_id is None)
        child = next(run for run in runs if run.parent_run_id is not None)
        assert child.parent_run_id == parent.id
        assert child.agent_id == specialist["id"]
        assert child.task == "Review the proposed change."
        assert child.result == "The review found no issues."
        assert parent.status == child.status == "completed"
    listed = client.get(f"/chats/{chat_id}/agent-runs")
    assert listed.status_code == 200
    assert {run["id"] for run in listed.json()} == {run.id for run in runs}
    detail = client.get(f"/chats/{chat_id}/agent-runs/{child.id}")
    assert detail.status_code == 200
    assert detail.json()["duration_ms"] is not None
    owner_cookies = dict(client.cookies)
    other = client.post(
        "/auth/register",
        json={
            "username": "other-user",
            "email": "other-user@example.test",
            "password": "a-strong-password",
        },
    )
    assert other.status_code == 201
    assert client.get(f"/chats/{chat_id}/agent-runs").status_code == 404
    client.cookies.clear()
    client.cookies.update(owner_cookies)


def test_agent_command_waits_for_approval_and_records_its_run(
    client, prompt_directory, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    user = _register(client)
    agent = _create_agent(
        client,
        name="Build",
        agent_type="main",
        allowed_tools=["run_command"],
        prompt="Build.",
    )
    workspace_path = tmp_path / "workspace"
    workspace_path.mkdir()
    with client.app.state.testing_session() as db:
        workspace = Workspace(name="Project", path=str(workspace_path))
        db.add(workspace)
        db.commit()
        workspace_id = workspace.id
    chat_id = _chat(client, user.id, workspace_id)
    provider = ScriptedProvider(
        [
            [
                GenerationChunk(
                    kind="tool_call",
                    tool_call_index=0,
                    tool_call_id="call-command",
                    tool_name="run_command",
                    content='{"command":"echo not-approved","cwd":"."}',
                )
            ]
        ]
    )
    monkeypatch.setattr(
        "services.ChatService.build_provider_registry",
        lambda db, user_id: ProviderRegistry([provider]),
    )

    def reject_execution(*args, **kwargs):
        raise AssertionError("The command ran without an approval.")

    monkeypatch.setattr("services.CommandService.subprocess.run", reject_execution)
    disconnect_checks = 0

    async def disconnect_after_approval() -> bool:
        nonlocal disconnect_checks
        disconnect_checks += 1
        return disconnect_checks >= 3

    async def collect() -> list[str]:
        with client.app.state.testing_session() as db:
            return [
                event
                async for event in stream_chat(
                    db,
                    db.get(User, user.id),
                    db.get(Chat, chat_id),
                    ChatStreamRequest(
                        content="Run a command.",
                        model="scripted:model",
                        agent_id=agent["id"],
                    ),
                    disconnect_after_approval,
                )
            ]

    events = asyncio.run(collect())

    approval = next(event for event in events if event.startswith("event: aprobacion"))
    assert '"kind":"command"' in approval
    with client.app.state.testing_session() as db:
        authorization = db.scalar(
            select(AuthorizationRequest).where(AuthorizationRequest.chat_id == chat_id)
        )
        run = db.scalar(select(AgentRun).where(AgentRun.chat_id == chat_id))
        assert authorization is not None
        assert authorization.status == "pending"
        assert authorization.agent_run_id == run.id
        assert run.status == "interrupted"
        tool_message = db.scalar(
            select(Message).where(
                Message.chat_id == chat_id,
                Message.role == "tool",
            )
        )
        assert tool_message is not None
        assert tool_message.metadata_json["result"] == "pending_approval"


def test_delegation_is_capped_and_specialists_cannot_delegate_recursively(
    client, prompt_directory, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = _register(client)
    main = _create_agent(
        client,
        name="Build",
        agent_type="main",
        allowed_tools=["delegate_task"],
        prompt="Build.",
    )
    specialist = _create_agent(
        client,
        name="Reviewer",
        agent_type="specialized",
        allowed_tools=["read_file"],
        prompt="Review.",
    )
    chat_id = _chat(client, user.id)
    scripts = []
    for index in range(3):
        scripts.append(
            [
                GenerationChunk(
                    kind="tool_call",
                    tool_call_index=0,
                    tool_call_id=f"delegate-{index}",
                    tool_name="delegate_task",
                    content=json.dumps(
                        {
                            "agent_id": specialist["id"],
                            "task": f"Review part {index}.",
                        }
                    ),
                )
            ]
        )
        scripts.append([GenerationChunk(kind="token", content=f"Result {index}.")])
    scripts.extend(
        [
            [
                GenerationChunk(
                    kind="tool_call",
                    tool_call_index=0,
                    tool_call_id="delegate-over-limit",
                    tool_name="delegate_task",
                    content=json.dumps(
                        {
                            "agent_id": specialist["id"],
                            "task": "Review one more part.",
                        }
                    ),
                )
            ],
            [GenerationChunk(kind="token", content="Delegation limit reached.")],
        ]
    )
    provider = ScriptedProvider(scripts)
    monkeypatch.setattr(
        "services.ChatService.build_provider_registry",
        lambda db, user_id: ProviderRegistry([provider]),
    )

    events = _collect(
        client,
        user.id,
        chat_id,
        ChatStreamRequest(
            content="Delegate reviews.",
            model="scripted:model",
            agent_id=main["id"],
        ),
    )

    assert any(event.startswith("event: fin") for event in events)
    with client.app.state.testing_session() as db:
        runs = list(db.scalars(select(AgentRun).where(AgentRun.chat_id == chat_id)))
        root = next(run for run in runs if run.parent_run_id is None)
        children = [run for run in runs if run.parent_run_id == root.id]
        assert len(children) == 3
        assert all(child.status == "completed" for child in children)
        tool_messages = list(
            db.scalars(
                select(Message).where(
                    Message.chat_id == chat_id,
                    Message.role == "tool",
                )
            )
        )
        over_limit_result = next(
            message
            for message in tool_messages
            if message.metadata_json["tool_call_id"] == "delegate-over-limit"
        )
        assert json.loads(over_limit_result.content)["status"] == "error"
    child_tool_sets = [
        {tool["function"]["name"] for tool in tools}
        for _, tools in provider.calls
        if tools and any(tool["function"]["name"] == "read_file" for tool in tools)
    ]
    assert child_tool_sets
    assert all("delegate_task" not in tools for tools in child_tool_sets)
