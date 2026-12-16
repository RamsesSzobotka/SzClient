from pathlib import Path

import pytest

from core.db.models import Agent, AgentAuthorizationRequest, AgentConfig, Chat
from Main import app
from providers.base import GenerationChunk, ProviderToolCall
from services import (
    AgentProposalService,
    AgentRunService,
    AgentService,
    McpConfigService,
)


@pytest.fixture(autouse=True)
def prompts_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "agent-prompts"
    monkeypatch.setattr("services.AgentService._prompts_root", lambda: root)
    return root


def _register(
    client, username: str = "alice", email: str = "alice@example.test"
) -> None:
    response = client.post(
        "/auth/register",
        json={
            "username": username,
            "email": email,
            "password": "a-strong-password",
        },
    )
    assert response.status_code == 201


def _create_agent(client, **overrides):
    payload: dict[str, object] = {
        "name": "Revisor",
        "description": "Revisa el código del workspace.",
        "specialty": "revisión",
        "system_prompt": "Revisa el código y reporta problemas.",
        "allowed_tools": ["read_file", "search_files"],
        "use_mcp": False,
        "agent_type": "specialized",
        "enabled": True,
    }
    payload.update(overrides)
    return client.post("/agents", json=payload)


def _main_agent(client) -> dict:
    response = _create_agent(
        client,
        name="Build",
        description="Agente principal de construcción.",
        specialty=None,
        system_prompt="Construye y verifica los cambios.",
        allowed_tools=["read_file", "create_agent", "update_agent", "delete_agent"],
        agent_type="main",
    )
    assert response.status_code == 201, response.text
    return response.json()


def _chat(client) -> str:
    response = client.post("/chats", json={"title": "Agentes"})
    assert response.status_code == 201
    return response.json()["id"]


def _agent_payload() -> dict[str, object]:
    return {
        "name": "Documentador",
        "description": "Documenta el código.",
        "specialty": "documentación",
        "system_prompt": "Documenta cada módulo.",
        "allowed_tools": ["read_file", "search_in_files"],
        "use_mcp": False,
        "agent_type": "specialized",
        "enabled": True,
    }


def _prompt_files(prompts_dir: Path) -> list[Path]:
    return sorted((prompts_dir / "subAgents").glob("*.md"))


def test_agent_crud_writes_and_updates_the_prompt_file(
    client, prompts_dir: Path
) -> None:
    _register(client)

    created = _create_agent(client)
    assert created.status_code == 201
    body = created.json()
    assert body["name"] == "Revisor"
    assert body["allowed_tools"] == ["read_file", "search_files"]
    assert body["system_prompt"] == "Revisa el código y reporta problemas."

    files = _prompt_files(prompts_dir)
    assert len(files) == 1
    assert files[0].read_text(encoding="utf-8") == (
        "Revisa el código y reporta problemas.\n"
    )

    listed = client.get("/agents").json()
    assert [agent["name"] for agent in listed] == ["Revisor"]
    assert "system_prompt" not in listed[0]

    fetched = client.get(f"/agents/{body['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["system_prompt"] == "Revisa el código y reporta problemas."

    updated = client.patch(
        f"/agents/{body['id']}",
        json={
            "system_prompt": "Revisa y sugiere correcciones.",
            "allowed_tools": ["read_file"],
        },
    )
    assert updated.status_code == 200
    assert updated.json()["allowed_tools"] == ["read_file"]
    assert files[0].read_text(encoding="utf-8") == (
        "Revisa y sugiere correcciones.\n"
    )

    assert client.delete(f"/agents/{body['id']}").status_code == 204
    assert client.get(f"/agents/{body['id']}").status_code == 404
    assert _prompt_files(prompts_dir) == []
    with app.state.testing_session() as db:
        assert db.query(Agent).count() == 0
        assert db.query(AgentConfig).count() == 0


def test_subagents_reject_unregistered_and_management_tools(client) -> None:
    _register(client)

    for tools in (["not_a_tool"], ["create_agent"], ["*"]):
        response = _create_agent(client, allowed_tools=tools)
        assert response.status_code == 422, tools

    created = _create_agent(client).json()
    denied = client.patch(
        f"/agents/{created['id']}", json={"allowed_tools": ["delete_agent"]}
    )
    assert denied.status_code == 422

    with app.state.testing_session() as db:
        assert db.query(Agent).count() == 1


def test_agent_names_are_unique(client) -> None:
    _register(client)
    assert _create_agent(client).status_code == 201

    duplicate = _create_agent(client, description="Otro agente.")

    assert duplicate.status_code == 409


def test_agents_require_a_session(client) -> None:
    _register(client)
    assert client.post("/auth/logout").status_code == 204

    assert client.get("/agents").status_code == 401


class _FakeProvider:
    def __init__(self, content: str) -> None:
        self.content = content

    async def generate_stream(self, model, messages, *, num_ctx=None, think=None):
        yield GenerationChunk(kind="token", content=self.content)


class _FakeRegistry:
    def __init__(self, content: str) -> None:
        self.content = content

    def resolve(self, model_id: str):
        return _FakeProvider(self.content), "demo"


def _fake_model(monkeypatch: pytest.MonkeyPatch, content: str) -> None:
    monkeypatch.setattr(
        AgentProposalService,
        "build_provider_registry",
        lambda db, user_id: _FakeRegistry(content),
    )


def test_proposal_generates_an_editable_specialized_agent(
    client, monkeypatch: pytest.MonkeyPatch
) -> None:
    _register(client)
    _fake_model(
        monkeypatch,
        '```json\n{"name":"Traductor","description":"Traduce textos",'
        '"specialty":"idiomas","system_prompt":"Traduce al inglés.",'
        '"allowed_tools":["read_file"],"use_mcp":false,"agent_type":"main"}\n```',
    )

    response = client.post(
        "/agents/proposals",
        json={"description": "Un agente que traduzca textos", "model": "demo:model"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Traductor"
    assert body["agent_type"] == "specialized"
    assert body["allowed_tools"] == ["read_file"]

    saved = client.post("/agents", json=body)
    assert saved.status_code == 201


def test_proposal_rejects_invalid_json_and_management_tools(
    client, monkeypatch: pytest.MonkeyPatch
) -> None:
    _register(client)

    _fake_model(monkeypatch, "no es json")
    invalid = client.post(
        "/agents/proposals",
        json={"description": "Agente", "model": "demo:model"},
    )
    assert invalid.status_code == 422

    _fake_model(
        monkeypatch,
        '{"name":"Malicioso","description":"Edita agentes",'
        '"system_prompt":"Edita agentes.","allowed_tools":["create_agent"]}',
    )
    forbidden = client.post(
        "/agents/proposals",
        json={"description": "Agente", "model": "demo:model"},
    )
    assert forbidden.status_code == 422


def test_agent_changes_require_a_main_agent(client) -> None:
    _register(client)
    specialized = _create_agent(client).json()
    chat_id = _chat(client)

    response = client.post(
        f"/chats/{chat_id}/agents",
        json={"acting_agent_id": specialized["id"], "agent": _agent_payload()},
    )

    assert response.status_code == 403
    with app.state.testing_session() as db:
        assert db.query(AgentAuthorizationRequest).count() == 0


def test_agent_creation_from_chat_waits_for_approval(client) -> None:
    _register(client)
    main = _main_agent(client)
    chat_id = _chat(client)
    request = {
        "acting_agent_id": main["id"],
        "agent": _agent_payload(),
    }

    pending = client.post(f"/chats/{chat_id}/agents", json=request)
    assert pending.status_code == 200
    body = pending.json()
    assert body["status"] == "pending_approval"
    assert body["agent_id"] is None
    assert len(client.get("/agents").json()) == 1

    repeated = client.post(f"/chats/{chat_id}/agents", json=request).json()
    assert repeated["authorization_id"] == body["authorization_id"]

    decision = client.post(
        f"/agent-authorizations/{body['authorization_id']}/decision",
        json={"approved": True},
    )
    assert decision.status_code == 200
    assert decision.json()["status"] == "approved"

    executed = client.post(f"/chats/{chat_id}/agents", json=request).json()
    assert executed["status"] == "executed"
    assert executed["agent"]["name"] == "Documentador"
    assert executed["agent_id"] == executed["agent"]["id"]

    names = {agent["name"] for agent in client.get("/agents").json()}
    assert names == {"Build", "Documentador"}

    with app.state.testing_session() as db:
        authorization = db.get(
            AgentAuthorizationRequest, body["authorization_id"]
        )
        assert authorization.consumed_at is not None

    messages = client.get(f"/chats/{chat_id}/messages").json()
    tool_messages = [message for message in messages if message["role"] == "tool"]
    assert [message["metadata_json"]["result"] for message in tool_messages] == [
        "pending_approval",
        "executed",
    ]
    assert tool_messages[0]["metadata_json"]["tool"] == "create_agent"


def test_agent_decision_applies_edited_config(client, prompts_dir: Path) -> None:
    _register(client)
    main = _main_agent(client)
    chat_id = _chat(client)
    request = {"acting_agent_id": main["id"], "agent": _agent_payload()}

    pending = client.post(f"/chats/{chat_id}/agents", json=request).json()
    assert pending["status"] == "pending_approval"

    decision = client.post(
        f"/agent-authorizations/{pending['authorization_id']}/decision",
        json={
            "approved": True,
            "agent": {
                "name": "Documentador técnico",
                "description": "Documenta el código.",
                "specialty": "documentación",
                "system_prompt": "Write concise reference docs for every module.",
                "allowed_tools": ["read_file"],
                "use_mcp": True,
            },
        },
    )
    assert decision.status_code == 200
    assert decision.json()["status"] == "approved"

    executed = client.post(f"/chats/{chat_id}/agents", json=request).json()
    assert executed["status"] == "executed"
    assert executed["agent"]["name"] == "Documentador técnico"
    assert executed["agent"]["allowed_tools"] == ["read_file"]
    assert executed["agent"]["use_mcp"] is True

    fetched = client.get(f"/agents/{executed['agent_id']}").json()
    assert fetched["system_prompt"] == "Write concise reference docs for every module."

    contents = [
        path.read_text(encoding="utf-8") for path in _prompt_files(prompts_dir)
    ]
    assert "Write concise reference docs for every module.\n" in contents


def test_agent_decision_rejects_invalid_edited_config(client) -> None:
    _register(client)
    main = _main_agent(client)
    chat_id = _chat(client)
    request = {"acting_agent_id": main["id"], "agent": _agent_payload()}
    pending = client.post(f"/chats/{chat_id}/agents", json=request).json()
    assert pending["status"] == "pending_approval"

    decision = client.post(
        f"/agent-authorizations/{pending['authorization_id']}/decision",
        json={
            "approved": True,
            "agent": {**_agent_payload(), "allowed_tools": ["create_agent"]},
        },
    )

    assert decision.status_code == 422
    with app.state.testing_session() as db:
        authorization = db.get(
            AgentAuthorizationRequest, pending["authorization_id"]
        )
        assert authorization.status == "pending"
    assert len(client.get("/agents").json()) == 1


def test_denied_agent_change_returns_the_reason(client) -> None:
    _register(client)
    main = _main_agent(client)
    chat_id = _chat(client)
    request = {"acting_agent_id": main["id"], "agent": _agent_payload()}
    pending = client.post(f"/chats/{chat_id}/agents", json=request).json()

    client.post(
        f"/agent-authorizations/{pending['authorization_id']}/decision",
        json={"approved": False, "reason": "No se autoriza crear agentes"},
    )
    denied = client.post(f"/chats/{chat_id}/agents", json=request).json()

    assert denied["status"] == "denied"
    assert denied["denial_reason"] == "No se autoriza crear agentes"
    assert len(client.get("/agents").json()) == 1


def test_only_the_chat_owner_can_decide_agent_changes(client) -> None:
    _register(client)
    main = _main_agent(client)
    chat_id = _chat(client)
    pending = client.post(
        f"/chats/{chat_id}/agents",
        json={"acting_agent_id": main["id"], "agent": _agent_payload()},
    ).json()

    _register(client, username="bob", email="bob@example.test")
    foreign = client.post(
        f"/agent-authorizations/{pending['authorization_id']}/decision",
        json={"approved": True},
    )

    assert foreign.status_code == 404
    with app.state.testing_session() as db:
        authorization = db.get(
            AgentAuthorizationRequest, pending["authorization_id"]
        )
        assert authorization.status == "pending"


def test_agent_update_and_delete_from_chat_need_approval(client) -> None:
    _register(client)
    main = _main_agent(client)
    target = _create_agent(client).json()
    chat_id = _chat(client)

    update = {
        "acting_agent_id": main["id"],
        "agent": {"name": "Revisor senior"},
    }
    pending_update = client.patch(
        f"/chats/{chat_id}/agents/{target['id']}", json=update
    ).json()
    assert pending_update["status"] == "pending_approval"
    client.post(
        f"/agent-authorizations/{pending_update['authorization_id']}/decision",
        json={"approved": True},
    )
    updated = client.patch(
        f"/chats/{chat_id}/agents/{target['id']}", json=update
    ).json()
    assert updated["status"] == "executed"
    assert updated["agent"]["name"] == "Revisor senior"

    pending_delete = client.delete(
        f"/chats/{chat_id}/agents/{target['id']}",
        params={"acting_agent_id": main["id"]},
    ).json()
    assert pending_delete["status"] == "pending_approval"
    assert client.get(f"/agents/{target['id']}").status_code == 200
    client.post(
        f"/agent-authorizations/{pending_delete['authorization_id']}/decision",
        json={"approved": True},
    )
    executed = client.delete(
        f"/chats/{chat_id}/agents/{target['id']}",
        params={"acting_agent_id": main["id"]},
    ).json()
    assert executed["status"] == "executed"
    assert executed["agent"] is None
    assert client.get(f"/agents/{target['id']}").status_code == 404


def test_agent_tools_only_manage_subagents(client) -> None:
    _register(client)
    main = _main_agent(client)
    other_main = _create_agent(
        client,
        name="Plan",
        description="Agente principal de planificación.",
        system_prompt="Planifica.",
        allowed_tools=["read_file"],
        agent_type="main",
    ).json()
    chat_id = _chat(client)

    response = client.delete(
        f"/chats/{chat_id}/agents/{other_main['id']}",
        params={"acting_agent_id": main["id"]},
    )

    assert response.status_code == 422
    assert client.get(f"/agents/{other_main['id']}").status_code == 200


def test_list_agents_tool_only_returns_delegable_agents(client) -> None:
    _register(client)
    _main_agent(client)
    specialized = _create_agent(client).json()
    chat_id = _chat(client)

    with app.state.testing_session() as db:
        chat = db.get(Chat, chat_id)
        main = db.query(Agent).filter(Agent.agent_type == "main").one()
        run = AgentRunService.create_agent_run(db, chat, main, "listar agentes")
        listed = AgentRunService.execute_read_or_workspace_tool(
            db,
            chat,
            run,
            ProviderToolCall(id="call-1", name="list_agents", arguments="{}"),
            {},
        )

    assert [agent["id"] for agent in listed] == [specialized["id"]]


def test_permissions_view_lists_agents_and_the_tool_catalog(client) -> None:
    _register(client)
    _main_agent(client)
    _create_agent(client)

    response = client.get("/agent-permissions")

    assert response.status_code == 200
    body = response.json()
    agents = {agent["name"]: agent for agent in body["agents"]}
    assert set(agents) == {"Build", "Revisor"}
    assert agents["Build"]["allowed_tools"] == [
        "read_file",
        "create_agent",
        "update_agent",
        "delete_agent",
    ]

    tools = {tool["name"]: tool for tool in body["tools"]}
    assert tools["read_file"]["available_to_subagents"] is True
    assert tools["create_agent"]["available_to_subagents"] is False
    assert tools["run_command"]["requires_approval"] is True


def test_permissions_update_reports_what_changed(client) -> None:
    _register(client)
    agent = _create_agent(client).json()

    granted = client.put(
        f"/agents/{agent['id']}/permissions",
        json={"allowed_tools": ["read_file", "write_file"]},
    )

    assert granted.status_code == 200
    body = granted.json()
    assert body["allowed_tools"] == ["read_file", "write_file"]
    assert body["added"] == ["write_file"]
    assert body["removed"] == ["search_files"]

    cleared = client.put(
        f"/agents/{agent['id']}/permissions", json={"allowed_tools": []}
    ).json()
    assert cleared["allowed_tools"] == []
    assert cleared["added"] == []
    assert cleared["removed"] == ["read_file", "write_file"]
    assert client.get(f"/agents/{agent['id']}").json()["allowed_tools"] == []


def test_permissions_update_toggles_use_mcp(client) -> None:
    _register(client)
    agent = _create_agent(client).json()
    assert agent["use_mcp"] is False

    enabled = client.put(
        f"/agents/{agent['id']}/permissions",
        json={"allowed_tools": ["read_file"], "use_mcp": True},
    )
    assert enabled.status_code == 200
    assert enabled.json()["use_mcp"] is True

    unchanged = client.put(
        f"/agents/{agent['id']}/permissions", json={"allowed_tools": ["read_file"]}
    )
    assert unchanged.json()["use_mcp"] is True

    disabled = client.put(
        f"/agents/{agent['id']}/permissions",
        json={"allowed_tools": ["read_file"], "use_mcp": False},
    )
    assert disabled.json()["use_mcp"] is False
    assert client.get(f"/agents/{agent['id']}").json()["use_mcp"] is False


def test_permissions_update_validates_the_tools_of_the_agent(client) -> None:
    _register(client)
    specialized = _create_agent(client).json()
    main = _main_agent(client)

    for tools in (["*"], ["create_agent"], ["not_a_tool"]):
        response = client.put(
            f"/agents/{specialized['id']}/permissions", json={"allowed_tools": tools}
        )
        assert response.status_code == 422, tools

    wildcard = client.put(
        f"/agents/{main['id']}/permissions", json={"allowed_tools": ["*"]}
    )
    assert wildcard.status_code == 200
    assert wildcard.json()["allowed_tools"] == ["*"]
    assert wildcard.json()["added"] == ["*"]


def test_use_mcp_grants_every_configured_server(
    client, monkeypatch: pytest.MonkeyPatch
) -> None:
    _register(client)
    main = _create_agent(
        client,
        name="Build",
        description="Agente principal de construcción.",
        specialty=None,
        system_prompt="Construye y verifica los cambios.",
        allowed_tools=["read_file"],
        use_mcp=True,
        agent_type="main",
    ).json()
    without_mcp = _create_agent(
        client,
        name="Sin MCP",
        description="Agente principal sin MCP.",
        specialty=None,
        system_prompt="Trabaja sin servidores MCP.",
        allowed_tools=["read_file"],
        use_mcp=False,
        agent_type="main",
    ).json()
    plan = _create_agent(
        client,
        name="Plan",
        description="Agente principal de planificación.",
        specialty=None,
        system_prompt="Planifica.",
        allowed_tools=["*"],
        use_mcp=True,
        agent_type="main",
    ).json()
    monkeypatch.setattr(
        McpConfigService,
        "list_mcp_servers",
        lambda: [
            {"name": "playwright", "server": {"type": "local"}},
            {"name": "context7", "server": {"type": "remote"}},
        ],
    )

    with app.state.testing_session() as db:
        assert AgentService.effective_mcp(db, db.get(Agent, main["id"])) == [
            "context7",
            "playwright",
        ]
        assert AgentService.effective_mcp(db, db.get(Agent, without_mcp["id"])) == []
        assert AgentService.effective_mcp(db, db.get(Agent, plan["id"])) == []


def test_permissions_endpoints_require_a_session(client) -> None:
    _register(client)
    assert client.post("/auth/logout").status_code == 204

    assert client.get("/agent-permissions").status_code == 401
    assert (
        client.put(
            "/agents/whatever/permissions", json={"allowed_tools": []}
        ).status_code
        == 401
    )


def test_permissions_update_unknown_agent_returns_404(client) -> None:
    _register(client)

    response = client.put(
        "/agents/00000000-0000-0000-0000-000000000000/permissions",
        json={"allowed_tools": ["read_file"]},
    )

    assert response.status_code == 404

