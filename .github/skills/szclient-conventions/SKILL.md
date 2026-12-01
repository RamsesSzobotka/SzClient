---
name: szclient-conventions
description: Core rules of the SzClient repository (frontend/backend split, documentation levels, architecture lock, AI development log, language rules). Trigger: load at the start of every task in this repo, before planning, editing files or opening a PR.
license: Apache-2.0
metadata:
  author: szclient
  version: "1.0"
---

# SzClient Conventions

SzClient is a conversational AI-agent platform. Python/FastAPI backend, React frontend,
SQLite storage, Ollama plus cloud model providers.

## Repository map

| Path | Content | Documentation allowed there |
|---|---|---|
| `backend/` | Python + FastAPI + uv | `backend/docs/` — backend only |
| `frontend/` | React + TypeScript + Tailwind | `frontend/docs/` — frontend only |
| `docs/` | Project-wide documentation | General only |

## Hard rules

1. **One-way dependency.** Frontend talks to backend through its HTTP API and nothing else.
   Backend never imports or references frontend code.
2. **Frontend does not touch data or providers.** No database drivers, no model/provider SDKs,
   no external API keys. Client-side validation is allowed as UX help; the backend remains
   the authority for permissions and data.
3. **Secrets only in `.env`**, never in `config.json`, code or the frontend. Never commit `.env`.
4. **Architecture is locked.** Read `docs/architecture.md` before changing structure. If a task
   requires a structural change, stop, explain what must change and why, and wait for approval.
   Do not silently reshape folders or layers.
5. **Documentation is separated by level.** Root `docs/` describes the whole project.
   `backend/docs/` must not mention frontend and vice versa. Never duplicate a doc across levels;
   link instead.
6. **Language.** Reply to the user in Spanish. Commits in Spanish. End-user text (UI copy,
   errors shown to users) in Spanish. Project documentation in Spanish. Skills and code
   identifiers in English.
7. **Do not create GitHub issues, branches or PRs unless the task requires it.** The workflow
   lives in `szclient-git-workflow`.
8. **Configuration lives in one place per side.** Backend: `.env` plus `core/config/`. Frontend:
   `frontend/.env` read only by `src/lib/config.ts`. No hardcoded URLs or duplicated values.

## AI development log

Every change made by an AI agent appends one row to `docs/Ai-Development-log.md`, in the same
commit as the change:

| Acción | Modelo | Razón | Fecha |
|---|---|---|---|
| Short description of what changed | Exact model name | Why it was done (request, bug, spec) | YYYY-MM-DD |

Log actions, not intentions. One row per change, appended at the end, oldest first.

## Related skills

| Topic | Skill |
|---|---|
| Backend layers, config, security | `szclient-backend` |
| Frontend boundaries and UI text | `szclient-frontend` |
| Issue → branch → commits → PR | `szclient-git-workflow` |
| Tests and red-test handling | `szclient-testing` |
| Docs levels and architecture updates | `szclient-docs` |
| Visual design (not configured yet) | `szclient-ui-ux` |
