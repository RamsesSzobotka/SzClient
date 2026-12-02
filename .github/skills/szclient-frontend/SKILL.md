---
name: szclient-frontend
description: Frontend rules for SzClient (Vite + React + TypeScript + Tailwind, feature folders, API-only boundary, Spanish UI copy, no direct data/provider access). Trigger: load before writing or reviewing any file under frontend/.
license: Apache-2.0
metadata:
  author: szclient
  version: "1.1"
---

# SzClient Frontend

Stack: Vite, React, TypeScript, Tailwind CSS, React Router, TanStack Query, Zustand only when
shared global state is genuinely needed.

## Structure

```
src/
├── api/          # client.ts + one module per backend resource
├── features/     # chat, agents, workspaces, models
├── components/   # generic reusable UI, no API calls
├── layouts/      # AppShell
├── hooks/        # shared hooks
├── lib/          # pure helpers + config.ts (only env reader)
├── types/        # generated from backend /openapi.json
├── App.tsx
└── main.tsx
```

- Features never import from other features. Shared code moves to `components/`, `hooks/` or `lib/`.
- A feature owns its components, its API module usage and its local types.
- `/chat` is the work area. Conversations live in the sidebar history, and a project is attached to
  the current chat rather than opened as a separate screen.
- Model selection lives in the chat composer. Agent administration lives in the Settings dialog.
- Do not add standalone `/workspaces`, `/agents`, `/models` or `/settings` pages.
- Read the full responsibility table in `docs/architecture.md` before adding a folder.

## Boundary — non-negotiable

- The only data source is the backend HTTP API, through `src/api/`. Components never call `fetch`
  directly.
- No database drivers, no SQL, no model/provider SDKs, no direct calls to Ollama or cloud providers.
- No API keys or secrets on the client. Base URL comes from `VITE_API_URL`.
- Client-side validation is UX only. Backend responses are the final word; do not duplicate
  permission or authorization logic in the UI.
- No business rules in components. Render state, send intent, show backend results.

## Configuration

One reader, no exceptions: `src/lib/config.ts` reads `import.meta.env` and exports a `config`
object. Every other file imports `config`; no other file touches `import.meta.env` and no URL is
hardcoded.

```ts
// src/lib/config.ts
export const config = { apiUrl: import.meta.env.VITE_API_URL } as const;
```

- Values change in `frontend/.env`; code does not change.
- `.env` stays untracked; `.env.example` is committed.
- `VITE_*` values are public in the browser bundle. Never put secrets there; provider credentials
  stay in the backend.

## Data layer

- `src/api/client.ts` centralizes base URL, headers, JSON handling and error normalization.
- One module per resource: `agents.ts`, `workspaces.ts`, `models.ts`, `chat.ts`.
- TanStack Query wraps each module; every call handles loading, error and empty states.
- Types come from `src/types/`, generated with `openapi-typescript` from the backend OpenAPI.
  Never hand-edit generated types; regenerate them.

## Copy and language

- All end-user visible text is in Spanish: labels, buttons, placeholders, empty states, toasts,
  validation and error messages.
- No hardcoded English in the UI.
- Never render a raw error or stack trace to the user.

## Commands

There is no `package.json` yet. Once initialized:

```bash
npm install
npm run dev
npm run build
```

Do not add a router, state library or test runner beyond the approved stack without asking.

## MCP tab

In the settings dialog, the MCP section lists the configured servers with their connection state
(`connected`, `connecting`, `disabled`, `error`) and tool count. The user can add, edit, enable,
disable, test and delete a server. Secrets are entered as `{env:NAME}` references only. Every action
goes through the backend API: the frontend never writes `config.json`. The backend format and
lifecycle are documented in `backend/docs/mcp.md`.

## Tests

Follow `szclient-testing`. Do not introduce a test framework on your own.
