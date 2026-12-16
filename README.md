# SzClient

Plataforma conversacional de escritorio para crear, configurar y usar agentes de IA. El usuario
chatea con modelos locales (Ollama) o en la nube, crea agentes especializados en lenguaje natural y
les delega tareas sobre **workspaces** reales, con acceso controlado a archivos y a comandos del
sistema.

---

## Arquitectura

```mermaid
graph TB
    subgraph "Frontend (React + TypeScript + Tailwind)"
        UI[Interfaz de Usuario]
        API_CLIENT[Cliente HTTP / src/api]
        HOOKS[Hooks de React]
        COMPONENTS[Componentes UI]
    end

    subgraph "Backend (Python + FastAPI)"
        ROUTES[Rutas HTTP]
        CTRL[Controllers]
        SERVICES[Services - Lógica de Negocio]
        
        subgraph "Core"
            CONFIG[Configuración centralizada]
            DB[(SQLite + ChromaDB)]
            SECURITY[Auth + Cifrado]
        end
        
        PROVIDERS[Proveedores de Modelos]
        MCP[MCP Client Service]
        TOOLS[Catálogo de Herramientas]
    end

    subgraph "Externo"
        OLLAMA[Ollama Local]
        CLOUD[Proveedores Cloud<br/>OpenCode Zen, NVIDIA]
        MCP_SERVERS[Servidores MCP<br/>stdio / Streamable HTTP]
    end

    UI --> HOOKS
    HOOKS --> API_CLIENT
    API_CLIENT -->|HTTP + SSE| ROUTES
    ROUTES --> CTRL
    CTRL --> SERVICES
    SERVICES --> DB
    SERVICES --> CONFIG
    SERVICES --> SECURITY
    SERVICES --> PROVIDERS
    SERVICES --> MCP
    SERVICES --> TOOLS
    PROVIDERS --> OLLAMA
    PROVIDERS --> CLOUD
    MCP --> MCP_SERVERS
```

### Flujo de Request

```mermaid
sequenceDiagram
    participant User as Usuario
    participant Frontend as Frontend (React)
    participant API as API Client
    participant Routes as Routes (FastAPI)
    participant Ctrl as Controllers
    participant Svcs as Services
    participant DB as SQLite / ChromaDB
    participant Providers as Proveedores / MCP

    User->>Frontend: Acción (chat, comando, archivo)
    Frontend->>API: Llamada tipada
    API->>Routes: HTTP Request
    Routes->>Ctrl: Delega
    Ctrl->>Svcs: Lógica de negocio
    alt Persistencia
        Svcs->>DB: Read/Write
    end
    alt Modelo IA
        Svcs->>Providers: Streaming / Embeddings
        Providers-->>Svcs: Tokens / Resultados
    end
    alt MCP Tools
        Svcs->>MCP_SERVERS: Ejecutar herramienta
        MCP_SERVERS-->>Svcs: Resultado
    end
    Svcs-->>Ctrl: Resultado
    Ctrl-->>Routes: HTTP Response
    Routes-->>API: JSON / SSE Stream
    API-->>Frontend: Eventos tipados
    Frontend-->>User: UI actualizada
```

### Capas del Backend

```mermaid
graph LR
    subgraph "HTTP Layer"
        R[Routes]
        C[Controllers]
    end

    subgraph "Business Logic"
        S[Services]
        TC[Tool Catalog]
        MCP[MCP Client]
    end

    subgraph "Data Layer"
        DB[(SQLAlchemy + SQLite)]
        CHROMA[(ChromaDB)]
        CFG[Config JSON + .env]
        SEC[Security / Auth]
    end

    subgraph "Providers"
        OLL[Ollama]
        CLD[Cloud Providers]
    end

    R --> C
    C --> S
    S --> DB
    S --> CHROMA
    S --> CFG
    S --> SEC
    S --> TC
    S --> MCP
    S --> OLL
    S --> CLD
    MCP --> MCP_SERVERS[MCP Servers]
```

---

## Tecnologías

| Parte | Stack |
|---|---|
| Backend | Python, FastAPI, `uv`, SQLAlchemy, Alembic, SQLite, ChromaDB, Ollama y proveedores cloud |
| Frontend | Vite, React, TypeScript, Tailwind CSS, React Router, react-markdown, Vitest |
| Streaming | SSE (`text/event-stream`) |
| Interfaz | Tema oscuro único, acento menta, escritorio (mínimo 1024×700) |

---

## Estructura

```
SzClient/
├── backend/    # Python: routes → controllers → services → (core/db | providers)
├── frontend/   # React: src/{api,features,components,layouts,hooks,lib,types}
└── docs/       # Documentación general del proyecto
```

---

## Documentación

| Documento | Contenido |
|---|---|
| [`docs/PRD.MD`](docs/PRD.MD) | Requerimientos del producto (RF-01..RF-16) |
| [`docs/architecture.md`](docs/architecture.md) | Arquitectura, capas, streaming y convenciones |
| [`docs/Documento-Final.md`](docs/Documento-Final.md) | Documento de entrega del MVP y comparación con el diseño original |
| [`docs/specs/`](docs/specs) | Outcome, reglas de negocio, API y criterios de aceptación |
| [`docs/issues.md`](docs/issues.md) | Backlog de issues del MVP y su estado |
| [`docs/Ai-Development-log.md`](docs/Ai-Development-log.md) | Registro de cambios hechos por IA |
| [`backend/docs/mcp.md`](backend/docs/mcp.md) · [`backend/docs/agents.md`](backend/docs/agents.md) | MCP y agentes en el backend |
| [`frontend/docs/ui-spec.md`](frontend/docs/ui-spec.md) · [`frontend/docs/testing.md`](frontend/docs/testing.md) | Interfaz y tests del frontend |
| [`backend/README.MD`](backend/README.MD) · [`frontend/README.MD`](frontend/README.MD) | Detalle por lado |

---

## Objetivos del Proyecto

### ✅ MVP Actual (En desarrollo / Completado)

- [x] **Autenticación y workspaces** — Login seguro, sesiones revocables, workspaces compartidos con rutas validadas
- [x] **Proveedores de modelos** — Ollama local + proveedores cloud (OpenCode Zen, NVIDIA) con credenciales cifradas
- [x] **Chat con streaming SSE** — Eventos `thinking`, `token`, `tool`, `aprobacion`, `uso`, `aviso`, `fin`, `error`
- [x] **Herramientas de archivos** — Listar, leer, escribir, editar, borrar, buscar con diffs y historial por chat
- [x] **Ejecución de comandos con aprobación** — `run_command` solo con autorización humana explícita
- [x] **Agentes especializados** — CRUD, creación por lenguaje natural, permisos por herramienta y MCP
- [x] **Orquestación Plan / Build** — Agentes principales con delegación a subagentes (máx. 3 rondas)
- [x] **MCP (Model Context Protocol)** — Definición en `config.json`, conexión stdio/HTTP, catálogo de herramientas
- [x] **RAG con ChromaDB** — Indexación incremental, extracción PDF/DOCX/HTML, búsqueda semántica por workspace
- [x] **Frontend base** — AppShell, sidebar, modal de configuración, composer, tema oscuro menta

### 🎯 Próximos Objetivos (Post-MVP)

#### 📁 Subida de archivos
- Arrastrar y soltar archivos en el chat para adjuntarlos al contexto
- Vista previa de imágenes, PDFs y código en la burbuja del usuario
- Procesamiento automático: indexación inmediata en ChromaDB del workspace asociado
- Límite de tamaño configurable por proveedor/modelo (`num_ctx`)

#### 🎤 Mensajes de voz
- Grabación de audio desde el composer (botón de micrófono)
- Transcripción automática (Whisper local o API cloud) antes de enviar
- Reproducción de respuestas de voz (TTS) opcional por mensaje del asistente
- Indicador visual de duración y estado de transcripción

#### 🧠 Memoria persistente
- **Memoria global por usuario**: hechos, preferencias y contexto cross-chat
- **Memoria por workspace**: resúmenes de proyecto, decisiones técnicas, patrones de código
- **Memoria por agente**: conocimiento especializado que el agente acumula
- Inyección automática en el system prompt según relevancia (RAG sobre memoria)
- Gestión desde UI: ver, editar, borrar entradas de memoria

#### ⚙️ Tareas automatizadas
- **Agendador interno** (cron-like) para ejecuciones recurrentes de agentes
- Disparadores: tiempo (cada N min/horas/días), eventos (nuevo archivo, push git, webhook)
- Definición en lenguaje natural: *"cada mañana a las 9 resume los cambios del repo"*
- Historial de ejecuciones con estado, logs y resultados consultables
- Integración con MCP para acciones externas (GitHub, Slack, email, etc.)

---

## Skills del proyecto

Reglas operativas por área en `.opencode/skills/`: convenciones, backend, frontend, flujo de git,
testing, documentación y UI/UX.

---

## Puesta en marcha

### Backend (Python 3.12 + `uv`)

```bash
cd backend
uv sync
uv run uvicorn Main:app --reload   # http://127.0.0.1:8000
uv run pytest -q
```

`GET /health` responde `200` con `{"status": "ok"}`. Copiar `backend/.env.example` a
`backend/.env` antes de arrancar; `.env` no se versiona.

### Frontend (Node + Vite)

```bash
cd frontend
npm install
npm run dev                        # http://127.0.0.1:5173
npm run build
```

Copiar `frontend/.env.example` a `frontend/.env` y ajustar `VITE_API_URL`.

### Despliegue local

1. Backend sin recarga: `cd backend; uv run uvicorn Main:app --host 127.0.0.1 --port 8000`. Al
   arrancar aplica `alembic upgrade head` y si sirve por HTTPS activar `SESSION_COOKIE_SECURE=true`.
2. Frontend compilado: `cd frontend; npm run build` genera `dist/`; servirlo con
   `npm run preview` o cualquier servidor estático y apuntar `VITE_API_URL` al backend.
3. Ollama local en `http://localhost:11434` (opcional); los proveedores cloud se conectan desde
   Configuración → Modelos y proveedores con su API key.

---

## Calidad

El pipeline de CI (`.github/workflows/ci.yml`) corre en cada PR a `dev` y `main`, y en cada push
a `dev`. Dos jobs en `ubuntu-latest`: uno para el backend y otro para el frontend.

### Backend (dentro de `backend/`)

```bash
uv sync
cp .env.example .env     # solo la primera vez
uv run ruff check .      # lint
uv run pyright           # tipos
uv run pytest -q         # tests
```

### Frontend (dentro de `frontend/`)

```bash
npm ci
npm run lint             # oxlint
npm run build            # tsc -b (tipos) + vite build
npm test                 # vitest (40 tests)
```

---

## Estado

MVP completo. Backend: autenticación por cookie, workspaces con rutas seguras, proveedores Ollama y
cloud, chats con historial y adjuntos, streaming SSE, herramientas de archivos con diffs, comandos y
operaciones de agentes con aprobación humana, orquestación Plan/Build, MCP real y RAG con ChromaDB.
Frontend: interfaz de escritorio completa (chat, panel de contexto, aprobaciones, documentos,
configuración y agentes), cubierta con 233 tests (193 de backend y 40 de frontend) y CI obligatorio.

---

## Cómo trabajar en el repositorio

`issue → rama → commits → PR a main`, con commits en español y su origen identificado (humano o
agente). Cada commit se registra en el AI Development Log con su enlace. El detalle está en
`.opencode/skills/szclient-git-workflow/SKILL.md`.