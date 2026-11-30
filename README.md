# SzClient

Plataforma conversacional de escritorio para crear, configurar y usar agentes de IA. El usuario
chatea con modelos locales (Ollama) o en la nube, crea agentes especializados en lenguaje natural y
les delega tareas sobre **workspaces** reales, con acceso controlado a archivos y a comandos del
sistema.

## Tecnologías

| Parte | Stack |
|---|---|
| Backend | Python, FastAPI, `uv`, SQLAlchemy, Alembic, SQLite, ChromaDB, Ollama y proveedores cloud |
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
| [`docs/CheckList.md`](docs/CheckList.md) | Seguimiento de entregables y avance |
| [`docs/issues.md`](docs/issues.md) | Backlog de issues del MVP |
| [`docs/Ai-Development-log.md`](docs/Ai-Development-log.md) | Registro de cambios hechos por IA |
| [`docs/PROJECT_ANALYSIS.md`](docs/PROJECT_ANALYSIS.md) | Análisis del proyecto anterior, material de referencia |
| [`frontend/docs/ui-spec.md`](frontend/docs/ui-spec.md) | Especificación visual y mockups |
| [`backend/README.MD`](backend/README.MD) · [`frontend/README.MD`](frontend/README.MD) | Detalle por lado |

## Skills del proyecto

Reglas operativas por área en `.opencode/skills/`: convenciones, backend, frontend, flujo de git,
testing, documentación y UI/UX.

## Estado

En desarrollo. El backend y el frontend aún no están inicializados; la documentación, el backlog y
las reglas de trabajo están completos.

## Cómo trabajar en el repositorio

`issue → rama → commits → PR a main`, con commits en español y su origen identificado (humano o
agente). Cada commit se registra en el AI Development Log con su enlace. El detalle está en
`.opencode/skills/szclient-git-workflow/SKILL.md`.
