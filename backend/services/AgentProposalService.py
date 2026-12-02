import json
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy.orm import Session

from core.config.settings import get_settings
from core.db.models import User
from models.AgentModel import AgentCreate, AgentProposalRequest
from providers.base import ProviderMessage
from providers.registry import build_provider_registry
from services.AgentService import (
    REGISTERED_TOOLS,
    AgentValidationError,
    validate_allowed_tools,
)
from services.ToolCatalog import TOOLS


PROPOSAL_PROMPT_PATH = Path("core/config/agents/agentProposal.md")


def _tools_section() -> str:
    return "\n".join(
        f"- {name}: {TOOLS[name].description}" for name in sorted(REGISTERED_TOOLS)
    )


def _proposal_prompt() -> str:
    settings = get_settings()
    path = settings.resolved_path(PROPOSAL_PROMPT_PATH)
    try:
        template = path.read_text(encoding="utf-8")
    except OSError as error:
        raise RuntimeError(
            "No se encontró el prompt de propuesta de agentes."
        ) from error
    return template.replace("{tools}", _tools_section())


def _extract_json(text: str) -> dict[str, object]:
    stripped = text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        stripped = "\n".join(lines).strip()
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start == -1 or end <= start:
        raise AgentValidationError(
            "El modelo no devolvió una configuración válida."
        )
    try:
        data = json.loads(stripped[start : end + 1])
    except json.JSONDecodeError as error:
        raise AgentValidationError(
            "El modelo no devolvió una configuración válida."
        ) from error
    if not isinstance(data, dict):
        raise AgentValidationError(
            "El modelo no devolvió una configuración válida."
        )
    return data


def _build_proposal(data: dict[str, object]) -> AgentCreate:
    values = dict(data)
    values["agent_type"] = "specialized"
    values["enabled"] = True
    values["allowed_mcp"] = values.get("allowed_mcp") or []
    try:
        proposal = AgentCreate.model_validate(values)
    except ValidationError as error:
        raise AgentValidationError(
            "El modelo devolvió una configuración incompleta o inválida."
        ) from error
    validate_allowed_tools(proposal.agent_type, proposal.allowed_tools)
    return proposal


async def propose_agent(
    db: Session, user: User, payload: AgentProposalRequest
) -> AgentCreate:
    registry = build_provider_registry(db, user.id)
    provider, model = registry.resolve(payload.model)
    messages = [
        ProviderMessage(role="system", content=_proposal_prompt()),
        ProviderMessage(role="user", content=payload.description),
    ]
    parts: list[str] = []
    async for chunk in provider.generate_stream(model, messages):
        if chunk.kind == "token":
            parts.append(chunk.content)
    return _build_proposal(_extract_json("".join(parts)))
