"""Catálogo de herramientas: única fuente de nombre, descripción y esquema."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, object]
    requires_approval: bool = False
    agent_management: bool = False
    agent_delegation: bool = False


def _object(
    properties: dict[str, object], required: list[str] | None = None
) -> dict[str, object]:
    schema: dict[str, object] = {
        "type": "object",
        "properties": properties,
        "additionalProperties": False,
    }
    if required:
        schema["required"] = required
    return schema


_PATH = {"type": "string", "description": "Path relative to the workspace root."}
_QUERY = {"type": "string", "description": "Text to look for."}
_LIMIT = {
    "type": "integer",
    "minimum": 1,
    "maximum": 500,
    "default": 100,
    "description": "Maximum number of results.",
}

TOOLS: dict[str, ToolSpec] = {
    spec.name: spec
    for spec in (
        ToolSpec(
            name="list_files",
            description="List the files and directories inside a workspace directory.",
            parameters=_object(
                {"path": {**_PATH, "default": ""}},
            ),
        ),
        ToolSpec(
            name="read_file",
            description="Read a UTF-8 text file from the workspace.",
            parameters=_object({"path": _PATH}, ["path"]),
        ),
        ToolSpec(
            name="write_file",
            description="Create or overwrite a workspace file with the given content.",
            parameters=_object(
                {
                    "path": _PATH,
                    "content": {
                        "type": "string",
                        "description": "Full file content.",
                    },
                },
                ["path", "content"],
            ),
        ),
        ToolSpec(
            name="edit_file",
            description=(
                "Replace one exact occurrence of old_text with new_text in a file."
            ),
            parameters=_object(
                {
                    "path": _PATH,
                    "old_text": {
                        "type": "string",
                        "description": "Exact text to replace; it must appear once.",
                    },
                    "new_text": {"type": "string", "description": "Replacement text."},
                },
                ["path", "old_text", "new_text"],
            ),
        ),
        ToolSpec(
            name="delete_file",
            description=(
                "Delete a workspace file. Every deletion needs the user's approval."
            ),
            parameters=_object({"path": _PATH}, ["path"]),
            requires_approval=True,
        ),
        ToolSpec(
            name="create_directory",
            description="Create a directory inside the workspace.",
            parameters=_object({"path": _PATH}, ["path"]),
        ),
        ToolSpec(
            name="search_files",
            description="Find workspace files whose name matches the query.",
            parameters=_object({"query": _QUERY, "limit": _LIMIT}, ["query"]),
        ),
        ToolSpec(
            name="search_in_files",
            description="Search text inside workspace files and return matching lines.",
            parameters=_object({"query": _QUERY, "limit": _LIMIT}, ["query"]),
        ),
        ToolSpec(
            name="search_documents",
            description=(
                "Busca fragmentos relevantes en el índice semántico del workspace "
                "y devuelve ruta, fragmento y puntuación. No indexa nada."
            ),
            parameters=_object(
                {
                    "query": {
                        "type": "string",
                        "description": "Consulta en lenguaje natural.",
                    },
                    "limit": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": 20,
                        "default": 5,
                        "description": "Número máximo de fragmentos a devolver.",
                    },
                },
                ["query"],
            ),
        ),
        ToolSpec(
            name="list_agents",
            description=(
                "List enabled specialized agents. Call this before starting a task to check "
                "whether one can do it better."
            ),
            parameters=_object({}),
        ),
        ToolSpec(
            name="get_agent",
            description="Read the description and permitted tools of an agent.",
            parameters=_object({"agent_id": {"type": "string"}}, ["agent_id"]),
        ),
        ToolSpec(
            name="delegate_task",
            description=(
                "Delegate one task to a specialized agent, wait for its result, and present "
                "that result to the user."
            ),
            parameters=_object(
                {
                    "agent_id": {"type": "string"},
                    "task": {
                        "type": "string",
                        "description": (
                            "A self-contained task for the specialized agent."
                        ),
                    },
                    "context": {
                        "type": "string",
                        "description": "Relevant context the specialized agent needs.",
                    },
                },
                ["agent_id", "task"],
            ),
            agent_delegation=True,
        ),
        ToolSpec(
            name="list_executions",
            description="List agent executions in the current chat.",
            parameters=_object({}),
        ),
        ToolSpec(
            name="get_execution_result",
            description="Read the result of an agent execution in the current chat.",
            parameters=_object({"run_id": {"type": "string"}}, ["run_id"]),
        ),
        ToolSpec(
            name="run_command",
            description=(
                "Run a shell command inside the workspace. Every run needs the "
                "user's approval before it executes. With background=true it "
                "starts the command and returns immediately with a process id."
            ),
            parameters=_object(
                {
                    "command": {
                        "type": "string",
                        "description": "Command to run.",
                    },
                    "cwd": {
                        "type": "string",
                        "default": ".",
                        "description": (
                            "Working directory relative to the workspace root."
                        ),
                    },
                    "background": {
                        "type": "boolean",
                        "default": False,
                        "description": (
                            "Start the command in the background without waiting "
                            "for it to finish."
                        ),
                    },
                },
                ["command"],
            ),
            requires_approval=True,
        ),
        ToolSpec(
            name="command_status",
            description=(
                "Read the state, exit code, and captured output of a command "
                "started in the background with run_command."
            ),
            parameters=_object(
                {
                    "process_id": {
                        "type": "string",
                        "description": (
                            "Process id returned by run_command with "
                            "background=true."
                        ),
                    },
                },
                ["process_id"],
            ),
        ),
        ToolSpec(
            name="stop_command",
            description=(
                "Stop a command started in the background with run_command and "
                "its child processes."
            ),
            parameters=_object(
                {
                    "process_id": {
                        "type": "string",
                        "description": (
                            "Process id returned by run_command with "
                            "background=true."
                        ),
                    },
                },
                ["process_id"],
            ),
        ),
        ToolSpec(
            name="propose_agent",
            description=(
                "Draft a configuration for a new subagent from a natural-language "
                "description. It saves nothing. Use it to show the user the draft "
                "after interviewing them about the permissions it needs and "
                "recommending the least privileges."
            ),
            parameters=_object(
                {
                    "description": {
                        "type": "string",
                        "description": "What the new subagent should do.",
                    },
                },
                ["description"],
            ),
            agent_management=True,
        ),
        ToolSpec(
            name="create_agent",
            description=(
                "Create a subagent only after interviewing the user, letting them "
                "choose the permissions, and confirming the proposed configuration."
            ),
            parameters=_object(
                {
                    "name": {"type": "string"},
                    "description": {"type": "string"},
                    "specialty": {"type": ["string", "null"]},
                    "system_prompt": {"type": "string"},
                    "allowed_tools": {"type": "array", "items": {"type": "string"}},
                    "use_mcp": {"type": "boolean"},
                },
                ["name", "description", "system_prompt"],
            ),
            requires_approval=True,
            agent_management=True,
        ),
        ToolSpec(
            name="update_agent",
            description=(
                "Change a subagent's configuration after the user approves the change."
            ),
            parameters=_object(
                {
                    "agent_id": {"type": "string"},
                    "name": {"type": "string"},
                    "description": {"type": "string"},
                    "specialty": {"type": ["string", "null"]},
                    "system_prompt": {"type": "string"},
                    "allowed_tools": {"type": "array", "items": {"type": "string"}},
                    "use_mcp": {"type": "boolean"},
                    "enabled": {"type": "boolean"},
                },
                ["agent_id"],
            ),
            requires_approval=True,
            agent_management=True,
        ),
        ToolSpec(
            name="delete_agent",
            description="Delete a subagent after the user approves the deletion.",
            parameters=_object({"agent_id": {"type": "string"}}, ["agent_id"]),
            requires_approval=True,
            agent_management=True,
        ),
    )
}
