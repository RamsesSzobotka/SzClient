# SzClient

Plataforma conversacional de escritorio para crear, configurar y usar agentes de IA. El usuario
chatea con modelos locales (Ollama) o en la nube, crea agentes especializados en lenguaje natural y
les delega tareas sobre **workspaces** reales, con acceso controlado a archivos y a comandos del
sistema.

## Tecnologías

| Parte | Stack |
|---|---|
| Backend | Python, FastAPI, `uv`, SQLAlchemy, Alembic, SQLite, Ollama y proveedores cloud |
| Frontend | Vite, React, TypeScript, Tailwind CSS, React Router, TanStack Query |
| Streaming | SSE (`text/event-stream`) |
| Interfaz | Tema oscuro único, acento menta, escritorio (mínimo 1024×700) |

## Estructura

```
SzClient/
├── backend/    # Python: routes → controllers → services → (core/db | providers)
├── frontend/   # React: src/{api,features,components,layouts,hooks,lib,types}
└── docs/       # Documentación general del proyecto
```

## Documentación

| Documento | Contenido |
|---|---|
| [`docs/PRD.MD`](docs/PRD.MD) | Requerimientos del producto (RF-01..RF-16) |
| [`docs/architecture.md`](docs/architecture.md) | Arquitectura, capas, streaming y convenciones |
| [`docs/issues.md`](docs/issues.md) | Backlog de issues del MVP y su estado |
| [`docs/Ai-Development-log.md`](docs/Ai-Development-log.md) | Registro de cambios hechos por IA |
| [`docs/PROJECT_ANALYSIS.md`](docs/PROJECT_ANALYSIS.md) | Análisis del proyecto anterior, material de referencia |
| [`backend/docs/mcp.md`](backend/docs/mcp.md) | Formato y ciclo de vida de los servidores MCP |
| [`frontend/docs/ui-spec.md`](frontend/docs/ui-spec.md) | Especificación visual y mockups |
| [`backend/README.MD`](backend/README.MD) · [`frontend/README.MD`](frontend/README.MD) | Detalle por lado |

## Skills del proyecto

Reglas operativas por área en `.opencode/skills/`: convenciones, backend, frontend, flujo de git,
testing, documentación y UI/UX.

## Puesta en marcha

Backend (Python 3.12 + `uv`):

```bash
cd backend
uv sync
uv run uvicorn Main:app --reload   # http://127.0.0.1:8000
uv run pytest -q
```

`GET /health` responde `200` con `{"status": "ok"}`. Copiar `backend/.env.example` a
`backend/.env` antes de arrancar; `.env` no se versiona.

Frontend (Node + Vite):

```bash
cd frontend
npm install
npm run dev                        # http://127.0.0.1:5173
npm run build
```

Copiar `frontend/.env.example` a `frontend/.env` y ajustar `VITE_API_URL`.

## Estado

Backend implementado: autenticación por cookie, workspaces con rutas seguras, proveedores Ollama y
cloud, chats con historial, streaming SSE y herramientas de archivos. El frontend está en
scaffolding: arranca con Vite, React, TypeScript y Tailwind, pero la interfaz todavía no existe.

## Cómo trabajar en el repositorio

`issue → rama → commits → PR a main`, con commits en español y su origen identificado (humano o
agente). Cada commit se registra en el AI Development Log con su enlace. El detalle está en
`.opencode/skills/szclient-git-workflow/SKILL.md`.
