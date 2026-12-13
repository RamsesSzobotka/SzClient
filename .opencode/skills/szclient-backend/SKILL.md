---
name: SzClient Backend
description: Backend rules for SzClient (FastAPI, uv, SQLAlchemy/Alembic, layered routes/controllers/services/providers, tool permissions, workspace isolation). Trigger: load before writing or reviewing any file under backend/.
license: Apache-2.0
metadata:
  author: szclient
  version: "1.0"
---

# SzClient Backend

Stack: Python, FastAPI, `uv` (dependencies and virtualenv), SQLAlchemy, Alembic, SQLite,
ChromaDB (optional/RAG), model providers (Ollama local, cloud APIs).

## Layers — one direction only

```
Request → routes → controllers → services → (core/db | providers | other services)
```

| Folder | May do | Must not do |
|---|---|---|
| `routes/` | Declare HTTP paths, delegate to a controller | Business logic, DB access |
| `controllers/` | Validate/shape request and response, pick status code, call one service | DB access, provider calls, complex branching |
| `services/` | Business logic, orchestration, permission checks, call db/providers | HTTP concerns |
| `providers/` | Talk to external model APIs (Ollama, cloud) | Business logic, DB access |
| `core/config/` | Public configuration, agent prompts | Secrets |
| `core/db/` | Migrations, connections, storage | Business logic |
| `core/security/` | JWT, encryption, access checks | Business logic |
| `utils/` | Pure helpers, formatting | Business logic, I/O side effects |

Service split: **DB services** touch `core/db/`; **provider services** touch `providers/` or
other services. Keep them apart.

## Configuración

- `core/config/config.json`: acceso público. Sección `mcp` (definición de servidores MCP, formato
  OpenCode: `mcp.servers.<nombre>` con `type: "local" | "remote"`). Los permisos de agente
  (`allowed_tools`, `use_mcp`) viven en la tabla `agent_configs`, no en este archivo.
- Un servidor MCP puede escribirse a mano en ese archivo o desde la pestaña MCP de la aplicación:
  ambas vías terminan en el mismo JSON. El backend recarga cuando el archivo cambia.
- Los secretos se referencian como `{env:NOMBRE}` y se resuelen desde `.env`.
- `.env`: secretos only (keys, tokens, DB credentials). Never commit it.
- Agent prompts are Markdown files in `core/config/agents/mainAgents/` and
  `core/config/agents/subAgents/`. Keep prompts out of Python strings.

## Security invariants (PRD §5.3, §6)

These are backend responsibilities and must never regress:

1. Tool access is enforced at execution time, per agent profile — not by prompt text or UI state.
2. `execute_command` requires explicit user approval bound to the exact command and directory.
   A modified command needs a new approval.
3. File tools must resolve the target path and reject anything outside the active workspace root
   (including `..` and symlinks).
4. Destructive operations and authorization requests must leave a traceable record.

## API contract

- Define request/response bodies with Pydantic models; never return raw ORM objects.
- Return proper HTTP status codes and a JSON error body the frontend can display.
- Messages shown to end users are in Spanish; internal log messages may be English.

## MCP

- Server definitions live in `core/config/config.json` under `mcp.servers`, OpenCode style:
  `type: "local"` (stdio, `command`, `cwd`, `environment`) or `type: "remote"` (Streamable HTTP,
  `url`, `headers`), plus `disabled` and `timeout`.
- Secrets are referenced as `{env:NAME}` and resolved from the backend `.env`. Never write a value.
- The file is the single source: it can be edited by hand or through the API. The backend reloads it
  when it changes on disk and reconnects affected servers.
- Writing goes through the backend (validated, atomic). The frontend never writes the file.
- Connected servers expose their tools to agents as `<server>_<tool>` and obey the agent's
  `use_mcp` flag: true grants every connected server, false grants none.
- Full format, lifecycle, API and security rules: `backend/docs/mcp.md`.

## Commands

```bash
cd backend
uv sync                 # install from lockfile
uv add <package>        # add a dependency (never pip install)
uv run alembic upgrade head
uv run pytest
```

Entry point is currently `backend/Main.py`. Check it before assuming a server command.

## When changing the schema

Add an Alembic migration for every model change. Never edit an applied migration; create a new
one. Data migrations must be reversible or explicitly documented as one-way.

## Tests

Follow `szclient-testing`. Permission checks and path-escape guards are mandatory test targets.
