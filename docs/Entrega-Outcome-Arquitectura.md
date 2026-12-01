# Entrega: Outcome + Arquitectura de alto nivel — SzClient

DSaIA-241 Proyecto Final. Pregunta 1: problema y outcome (texto). Pregunta 2: diagrama de
arquitectura de alto nivel (imagen exportada).

## 1. Problema / Outcome

**Problema.** Usar agentes de IA hoy exige configurar por separado prompts, herramientas, modelos y
entornos de ejecución. Crear un agente especializado requiere conocimientos técnicos, y coordinar
varios agentes o darles acceso controlado a un proyecto real no está al alcance de un usuario común.

**Outcome.** El usuario consigue, en una sola interfaz conversacional y sin escribir código:

- Conversar con modelos locales (Ollama) o en la nube eligiendo el modelo desde la misma pantalla.
- Crear y editar agentes especializados con instrucciones en lenguaje natural.
- Delegar una tarea compleja a un agente principal (Plan o Build) y que este coordine subagentes.
- Trabajar sobre un workspace leyendo y modificando archivos, con ejecución de comandos solo tras
  aprobación explícita del usuario.
- Usar herramientas externas a través de servidores MCP.
- Retomar el trabajo: conversaciones, agentes y ejecuciones quedan guardados.

**Criterios de éxito medibles (MVP).** Un usuario sin conocimientos de infraestructura logra:

1. Iniciar una conversación con un modelo local en menos de un minuto.
2. Crear un agente especializado sin tocar archivos de configuración.
3. Delegar una tarea a un agente y ver el resultado.
4. Ejecutar un comando solo aprobándolo; si se deniega, no se ejecuta.
5. Retomar conversaciones y ejecuciones guardadas tras reiniciar la aplicación.

Nada fuera del workspace es accesible. Las conversaciones y resultados persisten en SQLite.

**Texto para MS Teams (pregunta 1)**

SzClient es una plataforma de escritorio que permite crear, configurar y usar agentes de IA mediante una interfaz conversacional, sin escribir código. El problema que resuelve es que hoy usar agentes exige configurar por separado prompts, herramientas, modelos y entornos, y coordinar varios agentes sobre archivos reales queda fuera del alcance de un usuario común. El outcome que entrega es que el usuario converse con modelos locales (Ollama) o en la nube, cree y edite agentes especializados con instrucciones en lenguaje natural, delegue tareas que un agente principal coordine con subagentes, trabaje sobre un workspace leyendo y modificando archivos con ejecución de comandos solo tras aprobación explícita, use herramientas externas vía servidores MCP, y retome su trabajo porque conversaciones, agentes y ejecuciones persisten. Los criterios de éxito medibles del MVP son cinco: iniciar una conversación con un modelo local en menos de un minuto; crear un agente sin tocar archivos de configuración; delegar una tarea y recibir el resultado; ejecutar un comando solo tras aprobarlo; y retomar conversaciones y ejecuciones guardadas tras reiniciar. Además, nada fuera del workspace es accesible.

## 2. Integraciones / Herramientas

| elemento | tipo | qué aporta al usuario | por qué se necesita |
|---|---|---|---|
| Frontend React + TypeScript (Vite + Tailwind CSS) | interfaz de usuario | Chat, agentes, workspaces, modelos y ajustes en una sola app; no exige conocimientos técnicos | Es la única puerta del usuario; habla solo HTTP con el backend (`frontend/`, `frontend/README.MD`, `frontend/docs/ui-spec.md`). Planificado: `frontend/` aún no tiene `src/` ni `package.json` |
| Backend FastAPI (Python) | servicio API | Lógica de negocio, orquestación de agentes, permisos, persistencia y streaming centralizados | Separa la UI de la autoridad; flujo `routes → controllers → services → (providers / core.db)` (`backend/`, `backend/Main.py`). Planificado: esqueleto con capas vacías, `Main.py` vacío |
| Capas `routes` / `controllers` / `services` / `providers` | estructura backend | Cambios aislados, validación en backend, providers sin lógica de negocio | Convención fija del repo (`docs/architecture.md`, `backend/providers/README.MD`). Planificado: carpetas creadas, sin código |
| SQLite (SQLAlchemy + Alembic) | persistencia relacional | Conversaciones, mensajes, agentes, workspaces, ejecuciones y autorizaciones sobreviven a reinicios | Base principal del MVP (`docs/PRD.MD` 9.1, `backend/core/db/`, `backend/README.MD`). Planificado: esquema inicial pendiente; sin nombres de tablas definidos |
| Workspace en disco | sistema de archivos | Trabajo sobre proyectos reales con aislamiento; nada fuera del workspace es accesible | Herramientas de archivos y comandos confinadas al workspace (`docs/PRD.MD` 6.2, 8). Planificado |
| Ollama | proveedor de modelos locales | Modelos sin internet ni API key; detección y selección de modelos instalados | Integración inicial de modelos locales (`backend/providers/README.MD`, `docs/PRD.MD` 7.1; `http://localhost:11434`). Planificado |
| OpenCode Zen | proveedor cloud OpenAI-compatible | Modelos en la nube con la misma interfaz; credenciales solo en el backend | Primer proveedor cloud; arquitectura permite más proveedores compatibles (`backend/providers/README.MD`, `docs/PRD.MD` 7.2; `https://opencode.ai/zen/v1`; API key en `backend/.env`). Planificado |
| Servidores MCP (Model Context Protocol) | herramientas externas | Herramientas adicionales por servidor `local` (stdio) o `remote` (HTTP), con estado y permisos por agente | Integración real definida en `backend/docs/mcp.md`; `mcp.servers` en `backend/core/config/config.json` (hoy `{}`); `mcp.timeout.startup/catalog/execution`; secretos `{env:NOMBRE}`; API `/api/mcp/servers`. Planificado: código pendiente; `docs/PRD.MD` lo lista como futuro |
| Herramientas del workspace | herramientas del agente | Leer, buscar, escribir y borrar archivos; crear directorios; ejecutar comandos; agentes Plan (solo lectura) y Build | Perfiles por agente en `config.json`: `agents.plan.tools` (`list_files`, `read_file`, `search_files`, `search_in_files`), `agents.build.tools` (`*`), `agents.*.mcp`; set completo `docs/PRD.MD` 5. Planificado |
| Aprobación humana de comandos | control de operaciones | El usuario aprueba o deniega el comando exacto con su directorio; si cambia, se vuelve a pedir | Evento SSE `aprobacion` + `POST` independiente de respuesta; `docs/PRD.MD` 6.1, `docs/architecture.md`. Planificado |
| Server-Sent Events (SSE, `text/event-stream`) | streaming HTTP | Respuesta en streaming: `thinking`, `token`, `tool`, `aprobacion`, `uso`, `aviso`, `fin`, `error`; cancelación del cliente | `POST` + `fetch` + `ReadableStream`; contrato en `docs/architecture.md` y `frontend/README.MD`. Planificado |
| Configuración centralizada `config.json` + `.env` | configuración | Un solo lugar por dato; secretos solo en `.env`, nunca versionados ni expuestos al frontend | `backend/core/config/config.json`, `backend/.env` (vacío, no versionado; no hay `backend/.env.example`), `frontend/.env.example` con `VITE_API_URL`, `.gitignore` raíz ignora `.env`. `config.json` real hoy; agentes `.md` en `core/config/agents/mainAgents` y `subAgents` (vacíos) |
| ChromaDB | base de datos vectorial | Recuperación de contexto (RAG) sobre documentos | Contemplado como Planificado opcional, no requisito del MVP (`docs/PRD.MD` 9.3, `docs/architecture.md`, `backend/README.MD`; `chroma/` en `.gitignore`) |

## 3. Diagramas de arquitectura (alto nivel)

Estado actual verificado en el repo: arquitectura definida; backend en esqueleto (`Main.py` vacío, capas
vacías, `mcp.servers` `{}`, sin esquema SQLite, sin código de providers); frontend sin inicializar.
Lo no implementado está marcado **Planificado**. Rutas `/api/*` de chat y aprobación son objetivo;
las rutas MCP están fijadas en `backend/docs/mcp.md`. Eventos SSE exactos en `docs/architecture.md`.
Nombres de tablas SQLite pendientes.

### Diagrama principal (flujo de alto nivel)

```mermaid

flowchart TB
    U["Usuario"]

    subgraph FRONTEND["Frontend — React + TypeScript"]
        UI["Interfaz de usuario<br/>Chat · Agentes · Workspaces · Ajustes"]
    end

    subgraph BACKEND["Backend — FastAPI"]
        API["API REST + SSE"]
        ORQ["Orquestador de agentes<br/>Planificación · Ejecución · Subagentes"]
        TOOLS["Herramientas e integración MCP"]
        RAG["Sistema RAG<br/>Ingestión · Embeddings · Recuperación"]
        CONFIG["Configuración y seguridad"]
    end

    subgraph STORAGE["Almacenamiento"]
        DB[("SQLite<br/>Conversaciones · Usuarios · Ejecuciones")]
        CHROMA[("ChromaDB<br/>Embeddings · Colecciones vectoriales")]
        WS[("Workspace<br/>Archivos y proyectos")]
    end

    subgraph EXTERNAL["Servicios externos"]
        LLM["Proveedores LLM<br/>Ollama · OpenAI-compatible"]
        MCP["Servidores MCP<br/>Locales · Remotos"]
    end

    U --> UI
    UI <-->|"HTTP + SSE"| API
    API --> ORQ
    API --> CONFIG
    ORQ --> TOOLS
    ORQ --> RAG
    ORQ --> LLM
    TOOLS --> MCP
    RAG <-->|"Búsqueda y almacenamiento vectorial"| CHROMA
    ORQ --> DB
    ORQ --> WS

```

### Diagrama de secuencia (un turno de chat con aprobación y streaming SSE)

```mermaid
sequenceDiagram
  participant U as Usuario
  participant FE as Frontend React TS
  participant API as Backend FastAPI
  participant ORQ as Orquestador de agentes
  participant PROV as Proveedor de modelos
  participant TOOL as Herramienta o servidor MCP
  U->>FE: escribe mensaje y elige modelo
  FE->>API: POST petición de chat con workspace y modelo
  API->>ORQ: construye contexto y carga agente Plan o Build
  ORQ->>PROV: solicita generación con herramientas
  PROV-->>ORQ: respuesta con solicitud de herramienta
  alt herramienta con aprobación requerida
    API-->>FE: evento SSE aprobacion con id comando y directorio
    FE->>U: muestra tarjeta de aprobación
    U->>FE: aprueba o deniega el comando exacto
    FE->>API: POST respuesta de aprobación con el id
    API->>TOOL: ejecuta comando confinado al workspace si aprobado
  else herramienta sin aprobación
    API->>TOOL: ejecuta herramienta confinada al workspace
  end
  TOOL-->>ORQ: resultado de la herramienta o denegación sin ejecutar
  ORQ->>PROV: continúa con el resultado
  loop fragmentos de respuesta
    ORQ-->>API: fragmentos generados
    API-->>FE: eventos SSE token con texto
    FE->>U: renderiza Markdown en streaming
  end
  API-->>FE: eventos SSE uso y fin
  API->>API: persiste mensaje y ejecución en SQLite
  FE->>U: muestra respuesta completa
```

**Cómo exportar el diagrama como imagen (para MS Teams)**

1. Copiar el bloque `mermaid` del diagrama principal en https://mermaid.live y exportar **PNG** o
   **SVG** desde el editor.
2. En VS Code, abrir este archivo con vista previa Markdown (extensión Mermaid / Markdown Preview
   Enhanced) y guardar el diagrama renderizado como imagen.
3. Con `mermaid-cli` instalado aparte, ejecutar `mmdc -i docs/Entrega-Outcome-Arquitectura.md -o
   arquitectura.png` (no instalar nada para esta entrega; herramienta externa).

Recordatorio: la pregunta 1 va como **texto** (bloque `Texto para MS Teams (pregunta 1)` de la
sección 1) y la pregunta 2 va como **imagen** (diagrama exportado a PNG/SVG).

## 4. Trazabilidad

- [docs/architecture.md](architecture.md): fuente de verdad de estructura, capas, flujo, SSE, configuración.
- [docs/PRD.MD](PRD.MD): requisitos RF-01..RF-16, agentes Plan/Build, herramientas, workspaces, persistencia, alcance MVP.
- [backend/README.MD](../backend/README.MD): backend FastAPI, uv, SQLAlchemy/Alembic/SQLite, estado esqueleto.
- [backend/providers/README.MD](../backend/providers/README.MD): capa providers, Ollama, OpenCode Zen, interfaz común.
- [backend/docs/mcp.md](../backend/docs/mcp.md): configuración `mcp.servers`, claves, secretos, API `/api/mcp/*`.
- [backend/core/config/config.json](../backend/core/config/config.json): configuración real de `mcp` y `agents`.
- [frontend/README.MD](../frontend/README.MD) + [frontend/docs/ui-spec.md](../frontend/docs/ui-spec.md): frontend React/TS, SSE, UI.
- [docs/Ai-Development-log.md](Ai-Development-log.md): registro de cambios realizados por agentes de IA.
