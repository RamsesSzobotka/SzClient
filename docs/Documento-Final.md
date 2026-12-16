# SzClient — Documento final del MVP

**Proyecto:** SzClient, plataforma conversacional de agentes de IA
**Repositorio:** https://github.com/RamsesSzobotka/SzClient (rama de integración: `main`; desarrollo: `dev`)
**Fecha:** 2026-12-16

---

## 1. Qué es y cómo funciona

SzClient es una aplicación de escritorio donde el usuario conversa con modelos locales (Ollama) o en
la nube, crea agentes especializados en lenguaje natural y les delega tareas sobre **workspaces**
reales. Los agentes leen y modifican archivos del proyecto, usan herramientas de servidores MCP y
solo ejecutan comandos tras una aprobación humana explícita. Todo lo que ocurre queda registrado:
conversaciones, ejecuciones, cambios con su diff y decisiones de autorización.

El backend (Python/FastAPI) concentra la lógica, la persistencia y los proveedores; el frontend
(React/TypeScript) solo consume su API HTTP. Esa separación es la que garantiza que las credenciales
y los permisos vivan únicamente en el backend.

### Flujo de una petición con agente

```mermaid
sequenceDiagram
    participant U as Usuario
    participant FE as Frontend (React)
    participant API as Backend (FastAPI)
    participant AG as Agente Plan / Build
    participant LLM as Proveedor (Ollama / cloud)
    participant WS as Workspace + MCP
    U->>FE: mensaje, modelo, workspace y agente
    FE->>API: POST /chats/{id}/messages/stream
    API->>AG: construye contexto y permisos
    AG->>LLM: generación con herramientas
    LLM-->>AG: solicitud de herramienta
    alt requiere aprobación (comando, borrado, agente)
        API-->>FE: SSE aprobacion
        FE->>U: tarjeta Aprobar / Denegar
        U->>FE: decisión
        FE->>API: POST /authorizations/{id}/decision
    end
    AG->>WS: ejecuta herramienta con ruta validada
    WS-->>AG: resultado
    AG->>LLM: continúa con el resultado
    LLM-->>API: fragmentos de respuesta
    API-->>FE: SSE thinking / token / tool / uso / fin
    API->>API: persiste mensaje, ejecución y diffs en SQLite
    FE->>U: Markdown en streaming
```

### Arquitectura final

Componentes que existen al clonar el repositorio. Los marcados con (*) necesitan que el usuario
configure algo (un modelo instalado, una API key o un servidor MCP).

```mermaid
flowchart TB
    U["Usuario"]

    subgraph FE["Frontend — React + TypeScript + Tailwind (Vite)"]
        UI["AppShell + /chat<br/>chat, historial, panel de contexto"]
        CLI["src/api — cliente HTTP tipado"]
        SSE["Consumo SSE (fetch + ReadableStream)"]
    end

    subgraph BE["Backend — FastAPI"]
        RT["routes → controllers"]
        SV["services<br/>Chat · Agent · Workspace · Attachment · McpClient"]
        ORQ["Orquestación Plan / Build<br/>delegación a subagentes"]
        TOOLS["Catálogo de herramientas<br/>y aprobaciones"]
        PROV["providers<br/>Ollama · OpenCode Zen · NVIDIA"]
        SEC["Sesiones, cifrado Fernet<br/>y validación de rutas"]
    end

    subgraph DATA["Almacenamiento local"]
        SQL[("SQLite<br/>16 tablas")]
        CH[("ChromaDB<br/>embeddings por workspace")]
        FS[("Workspace<br/>archivos del proyecto")]
        AT[("data/attachments<br/>adjuntos del usuario")]
    end

    subgraph EXT["Servicios externos"]
        OLL["Ollama local (*)"]
        CLD["Proveedores cloud (*)"]
        MCP["Servidores MCP (*)<br/>stdio / Streamable HTTP"]
    end

    U --> UI --> CLI -->|"HTTP + SSE"| RT
    RT --> SV
    SV --> ORQ
    SV --> TOOLS
    SV --> PROV
    SV --> SEC
    ORQ --> SQL
    TOOLS --> FS
    TOOLS --> MCP
    PROV --> OLL
    PROV --> CLD
    SV --> CH
    SV --> AT
    SEC --> SQL
```

Capas del backend: `routes → controllers → services → (core/db | providers | servicios)`. El
frontend nunca accede a datos ni a proveedores. Detalle completo en
[architecture.md](architecture.md).

---

## 2. Repositorio Git

https://github.com/RamsesSzobotka/SzClient

Se trabajó con ramas por issue (`feat/`, `fix/`, `test/`, `chore/`) y PR a `main`; `dev` fue la rama
de integración. Historial de 26 PRs fusionados, uno por issue o bloque de issues.

## 3. Issues

- Backlog completo con su estado: [issues.md](issues.md).
- Issues en GitHub: https://github.com/RamsesSzobotka/SzClient/issues
- Cerradas: SZ-01..SZ-22 y SZ-24. Abierta: SZ-23 (esta entrega de documentación).

Cada issue tiene objetivo, alcance, criterios de aceptación y dependencias; el backlog enlaza cada
`SZ-xx` con su issue real.

## 4. Commits identificables

Cada commit indica su origen: `Origen: agente` con `Co-Authored-By` del modelo, u `Origen: humano`.

| Origen | Commit | Qué contiene |
|---|---|---|
| Humano | [0876802](https://github.com/RamsesSzobotka/SzClient/commit/0876802) | PRD y arquitectura inicial, definición de la configuración de agentes |
| Humano | [5655d28](https://github.com/RamsesSzobotka/SzClient/commit/5655d28) | Arquitectura inicial del repositorio |
| Humano | [b012178](https://github.com/RamsesSzobotka/SzClient/commit/b012178) | Corrección de la generación del título de los chats |
| Humano | [6c62a98](https://github.com/RamsesSzobotka/SzClient/commit/6c62a98) | Mejoras de rendimiento del frontend |
| Agente (DeepSeek V4.1 Flash Free) | [f96cd01](https://github.com/RamsesSzobotka/SzClient/commit/f96cd01) | Inicialización del backend con uv y endpoint de salud |
| Agente (Copilot) | [d2be663](https://github.com/RamsesSzobotka/SzClient/commit/d2be663) | Corrección de 15 errores detectados en la revisión de SZ-01..SZ-14 |
| Agente (DeepSeek V4.1 Flash Free) | [62161e0](https://github.com/RamsesSzobotka/SzClient/commit/62161e0) | CRUD de agentes y aprobación de sus operaciones (SZ-10) |
| Agente (DeepSeek V4.1 Flash Free) | [7addf0c](https://github.com/RamsesSzobotka/SzClient/commit/7addf0c) | Tests de las invariantes de seguridad (SZ-20) |
| Agente (DeepSeek V4.1 Flash Free) | [88a4e4d](https://github.com/RamsesSzobotka/SzClient/commit/88a4e4d) | Workflow de CI con lint, tipos, tests y build (SZ-22) |
| Agente (DeepSeek V4.1 Flash Free) | [7c8f1ef](https://github.com/RamsesSzobotka/SzClient/commit/7c8f1ef) | Adjuntos en el chat enviados a los modelos |

## 5. Pull requests

Base `main`, 26 PRs fusionados:

| PR | Contenido |
|---|---|
| [#25](https://github.com/RamsesSzobotka/SzClient/pull/25) | Inicializar backend y frontend (SZ-01) |
| [#26](https://github.com/RamsesSzobotka/SzClient/pull/26) | Configuración centralizada del backend (SZ-02) |
| [#27](https://github.com/RamsesSzobotka/SzClient/pull/27) | Esquema de datos y migraciones (SZ-03) |
| [#28](https://github.com/RamsesSzobotka/SzClient/pull/28) | Sesiones seguras y workspaces (SZ-04) |
| [#29](https://github.com/RamsesSzobotka/SzClient/pull/29) | Proveedores Ollama y cloud (SZ-05) |
| [#30](https://github.com/RamsesSzobotka/SzClient/pull/30) | Streaming SSE del chat (SZ-06) |
| [#31](https://github.com/RamsesSzobotka/SzClient/pull/31) | Chats e historial (SZ-07) |
| [#32](https://github.com/RamsesSzobotka/SzClient/pull/32) | Herramientas seguras de workspace (SZ-08) |
| [#33](https://github.com/RamsesSzobotka/SzClient/pull/33) | Refuerzo del backend y documentación alineada |
| [#34](https://github.com/RamsesSzobotka/SzClient/pull/34) | Comandos con aprobación humana (SZ-09) |
| [#35](https://github.com/RamsesSzobotka/SzClient/pull/35) | CRUD de agentes y aprobaciones (SZ-10) |
| [#36](https://github.com/RamsesSzobotka/SzClient/pull/36) | Orquestación Plan / Build (SZ-11) |
| [#37](https://github.com/RamsesSzobotka/SzClient/pull/37) | Configuración MCP y CRUD de servidores (SZ-12) |
| [#38](https://github.com/RamsesSzobotka/SzClient/pull/38) | Indexación RAG con ChromaDB (SZ-13) |
| [#39](https://github.com/RamsesSzobotka/SzClient/pull/39) | Base del frontend y AppShell (SZ-14) |
| [#40](https://github.com/RamsesSzobotka/SzClient/pull/40) | Correcciones de la revisión del backend |
| [#41](https://github.com/RamsesSzobotka/SzClient/pull/41) | Chat conversacional (SZ-15) |
| [#42](https://github.com/RamsesSzobotka/SzClient/pull/42) | Aprobación de operaciones desde el chat (SZ-17) |
| [#43](https://github.com/RamsesSzobotka/SzClient/pull/43) | Configuración y selector de workspaces (SZ-18) |
| [#44](https://github.com/RamsesSzobotka/SzClient/pull/44) | Panel de contexto y diffs (SZ-16) |
| [#45](https://github.com/RamsesSzobotka/SzClient/pull/45) | Administración de agentes y modelos (SZ-19) |
| [#46](https://github.com/RamsesSzobotka/SzClient/pull/46) | Conexión MCP y herramientas por agente (SZ-24) |
| [#47](https://github.com/RamsesSzobotka/SzClient/pull/47) | Tests de invariantes de seguridad (SZ-20) |
| [#48](https://github.com/RamsesSzobotka/SzClient/pull/48) | Tests del frontend con Vitest (SZ-21) |
| [#49](https://github.com/RamsesSzobotka/SzClient/pull/49) | CI con lint, tipos, tests y build (SZ-22) |
| [#51](https://github.com/RamsesSzobotka/SzClient/pull/51) | Adjuntos en el chat y panel de documentos (#50) |

## 6. Pruebas automatizadas

| Suite | Cantidad | Comando |
|---|---|---|
| Backend (pytest) | 193 tests (192 pasan y 1 se omite en Windows sin privilegio de symlink) | `cd backend; uv run pytest -q` |
| Frontend (Vitest + Testing Library) | 40 tests | `cd frontend; npm test` |
| **Total** | **233 tests** | CI: `.github/workflows/ci.yml` |

Cubren aislamiento de rutas del workspace, aprobación de comandos y su caducidad, permisos de
herramientas por agente, cifrado de credenciales, chats, streaming, adjuntos y los componentes
críticos de la interfaz (composer, bloque Pensando, aprobación, panel de contexto, configuración).

## 7. Pruebas unitarias

Las pruebas unitarias están en el repositorio y son las 233 anteriores: `backend/tests/` (pytest,
incluye tests de servicios y de API) y `frontend/src/**/*.test.ts(x)` (Vitest sobre lógica y
componentes). El runner y las convenciones están en [frontend/docs/testing.md](../frontend/docs/testing.md).

## 8. Historial de cambios

| Fecha | Hito | Issues / PRs |
|---|---|---|
| 2026-11-26 | PRD, arquitectura inicial y definición de la configuración de agentes. | humano |
| 2026-11-30 | Base documental: exclusión de secretos, arquitectura, especificación visual, skills del proyecto, READMEs y backlog de 24 issues. | #1..#24 definidos |
| 2026-12-01 | Cimientos y backend base: entorno, configuración centralizada, esquema con Alembic, sesiones y workspaces seguros, proveedores, streaming SSE y chats. | #25..#31 |
| 2026-12-02 | Herramientas de workspace, comandos con aprobación, agentes, orquestación Plan/Build, MCP y RAG; base del frontend; revisión de 15 hallazgos. | #32..#40 |
| 2026-12-03 | Chat completo, aprobaciones desde la interfaz, workspaces y proveedores cloud en la UI. | #41..#43 |
| 2026-12-04 | Panel de contexto, diffs por archivo y actividad de subagentes. | #44 |
| 2026-12-05..07 | Administración de agentes, entrevista de permisos, delegación previa y detalle de aprobaciones. | #45 |
| 2026-12-09 | Borrado lógico de chats, título generado por el modelo, deshacer/mantener cambios y rediseño del panel. | SZ-24 |
| 2026-12-10..11 | Conexión MCP real (stdio y HTTP), permisos por agente y rediseño de la pestaña MCP. | #46 |
| 2026-12-13..14 | 233 tests, Vitest, CI con lint/tipos/tests/build, ruff y pyright; tests herméticos en Linux. | #47..#49 |
| 2026-12-15..16 | Adjuntos y gestor de documentos, iconos, títulos de chat y optimización del renderizado. | #51 |

Detalle fila a fila en [Ai-Development-log.md](Ai-Development-log.md).

## 9. Modelo de datos

SQLite con SQLAlchemy y migraciones Alembic (`backend/core/db/migrations/`). 16 tablas.

| Tabla | Función |
|---|---|
| `users` | Cuenta de acceso; guarda `password_hash`, nunca la contraseña. |
| `user_sessions` | Sesiones revocables; solo el hash SHA-256 del token, vencimiento y revocación. |
| `user_settings` | Preferencias del cliente por usuario. |
| `providers` | Proveedores del usuario con `api_key_encrypted`; Ollama local es compartido y de solo lectura. |
| `workspaces` | Proyectos del equipo: nombre, ruta, fechas. Compartidos. |
| `workspace_state` | Fila única con el workspace activo global. |
| `workspace_index_files` | Manifiesto de indexación por workspace, archivo y modelo (`size`, `mtime`); evita reembeber sin cambios. |
| `chats` | Conversación por usuario; conserva workspace y `deleted_at` (borrado lógico). Sin modelo fijo. |
| `messages` | Historial ordenado: rol, contenido, `thinking`, modelo/proveedor, `interrupted` y adjuntos en `metadata_json`. |
| `attachments` | Archivo subido: nombre, mime, tamaño, ruta; `chat_id` nulo hasta enviarse; deduplicado por SHA-256. |
| `workspace_changes` | Diff por operación y archivo, con `before_content` y `kept` para deshacer o mantener. |
| `agents` | Agentes compartidos con nombre, descripción, especialidad y `prompt_path` en Markdown. |
| `agent_configs` | Permisos por agente: `allowed_tools` validado contra el catálogo y `use_mcp`. |
| `agent_runs` | Ejecuciones Plan/Build y subagentes: padre, estado, tarea, resultado, `thinking` y fechas. |
| `authorization_requests` | Comando exacto, directorio, decisión y `consumed_at` (un solo uso). |
| `agent_authorization_requests` | Operación de agente (`create`/`update`/`delete`), configuración propuesta y consumo. |

Relaciones: un usuario tiene chats, adjuntos y proveedores; un chat tiene mensajes, ejecuciones y
cambios; un workspace tiene cambios e índice; un agente tiene configuración y ejecuciones. Las
llamadas de herramientas no tienen tabla propia: quedan como mensajes `tool`.

## 10. AI Development Log

Archivo: [`docs/Ai-Development-log.md`](Ai-Development-log.md). Registro append-only con formato
`Acción | Modelo | Razón | Fecha | Commit`, una fila por cambio hecho por un agente y enlace al
commit correspondiente.

Registros más relevantes:

- Configuración centralizada del backend con Pydantic Settings (SZ-02).
- Esquema relacional y cifrado de API keys con Fernet (SZ-03).
- Sesiones revocables y validación de rutas del workspace (SZ-04).
- Streaming SSE con eventos ordenados y turno interrumpido (SZ-06).
- `run_command` con aprobación exacta, de un solo uso y con caducidad (SZ-09).
- Orquestación Plan/Build con delegación acotada (SZ-11).
- Cliente MCP con transportes stdio y Streamable HTTP (SZ-24).
- 15 correcciones de la revisión de integración (commit `d2be663`).
- 233 tests y CI obligatorio (SZ-20..SZ-22).
- Adjuntos en el chat y gestor de documentos (#50).

## 11. Specs

| Spec | Ubicación |
|---|---|
| Outcome | [docs/specs/outcome.md](specs/outcome.md) |
| Arquitectura | [docs/architecture.md](architecture.md) |
| Reglas de negocio | [docs/specs/business-rules.md](specs/business-rules.md) |
| API | [docs/specs/api.md](specs/api.md) |
| Criterios de aceptación | [docs/specs/acceptance-criteria.md](specs/acceptance-criteria.md) |
| Requisitos del producto | [docs/PRD.MD](PRD.MD) |
| AI Development Log | [docs/Ai-Development-log.md](Ai-Development-log.md) |
| Especificación visual | [frontend/docs/ui-spec.md](../frontend/docs/ui-spec.md) |
| Agentes (backend) | [backend/docs/agents.md](../backend/docs/agents.md) |
| MCP (backend) | [backend/docs/mcp.md](../backend/docs/mcp.md) |
| Testing (frontend) | [frontend/docs/testing.md](../frontend/docs/testing.md) |

## 12. README

El repositorio ya incluye el README; no se reproduce aquí. Se actualizó con los comandos reales de
instalación, ejecución, tests y despliegue, y con el estado final del proyecto.

- [README.md](../README.md) — visión general, arquitectura, puesta en marcha y calidad.
- [backend/README.MD](../backend/README.MD) — API, autenticación, workspaces, proveedores y MCP.
- [frontend/README.MD](../frontend/README.MD) — stack, estructura, comandos y reglas.

## 13. Comparación: diagrama original vs. final

El diagrama original ([DiagramaOriginal.png](DiagramaOriginal.png)) describía la arquitectura
**planificada** antes de escribir código. El final refleja lo construido.

| Aspecto | Original | Final |
|---|---|---|
| Frontend | Una caja "Interfaz de usuario" | AppShell con `/chat`, historial, panel de contexto, modal de configuración y consumo SSE propio |
| API | "API REST + SSE" genérica | 66 endpoints agrupados por recurso, sesión por cookie y contrato SSE de 9 eventos |
| Orquestación | "Orquestador de agentes" abstracto | Plan y Build con permisos validados, delegación máxima de 3 y `agent_runs` persistidas |
| Herramientas | "Herramientas e integración MCP" | Catálogo único con permisos por agente, diffs por chat y aprobaciones de un solo uso |
| MCP | Servidores como destino previsto | Cliente real con stdio y Streamable HTTP, estados de conexión y catálogo por servidor |
| RAG | "Sistema RAG" como módulo | Indexación incremental por `mtime` y búsqueda semántica por workspace y modelo |
| Almacenamiento | SQLite, ChromaDB y workspace | Los mismos, más `data/attachments` y 16 tablas con migraciones versionadas |
| Seguridad | Caja "Configuración y seguridad" | Sesiones revocables, Fernet para API keys y validación de rutas al ejecutar cada herramienta |

**Mejoras respecto al plan:** aprobaciones con caducidad y consumo atómico; permisos por agente en
base de datos en lugar de `config.json`; adjuntos con deduplicación; panel de contexto con deshacer y
mantener cambios; CI obligatorio con 233 tests; y documentación separada por niveles con specs
verificables. Lo único que el diagrama original anticipaba y quedó fuera del MVP es la ejecución
paralela de agentes y la memoria de largo plazo, tal como declaraba el PRD.

---

## Referencias

- [architecture.md](architecture.md) — estructura, capas, SSE, configuración y persistencia.
- [specs/](specs/) — outcome, reglas de negocio, API y criterios de aceptación.
- [issues.md](issues.md) — backlog y estado por issue.
- [Ai-Development-log.md](Ai-Development-log.md) — trazabilidad de cada cambio.
