# Backlog de issues — SzClient

Backlog del MVP derivado del PRD, la arquitectura y la especificación de UI, con su estado real en
`main`. Son 24 issues (SZ-01..SZ-24); los identificadores `SZ-xx` son internos y cada título enlaza a
su issue real en GitHub.

Orden de ejecución recomendado = orden de dependencias. Cada issue sigue el flujo
`issue → rama → commits → PR a main`.

Criterios comunes a todas: commits y textos de interfaz en español, código con las capas
definidas en `docs/architecture.md`, tests nuevos para la lógica no trivial, fila en
`docs/Ai-Development-log.md` y documentación actualizada cuando la issue toque estructura.

## Estado del backlog

| Fase | Issues | Cerradas | Pendientes |
|---|---|---|---|
| F0 Cimientos | SZ-01..SZ-03 | 3 | 0 |
| F1 Backend | SZ-04..SZ-13, SZ-24 | 11 | 0 |
| F2 Frontend | SZ-14..SZ-19 | 6 | 0 |
| F3 Calidad | SZ-20..SZ-23 | 3 | 1 |
| **Total** | **24** | **23** | **1** |

Cada issue cerrada indica su PR; las no marcadas siguen pendientes.

## Ruta mínima de implementación

| Prioridad | Issues |
|---|---|
| Núcleo | SZ-09, SZ-11, SZ-14..SZ-17, SZ-20, SZ-23 |
| Extras | SZ-10, SZ-12, SZ-13, SZ-18, SZ-19, SZ-21, SZ-22, SZ-24 |

---

## Fase 0 — Cimientos

### [SZ-01](https://github.com/RamsesSzobotka/SzClient/issues/1) · Configuración del entorno
**Estado:** cerrado · PR #25

**Objetivo:** dejar el repositorio ejecutable de punta a punta.
**Alcance:** inicializar el backend con `uv` (`pyproject.toml`, `uv.lock`, `Main.py` con aplicación
FastAPI y endpoint de salud) y el frontend con Vite + React + TypeScript + Tailwind, con la
estructura `src/{api,features,components,layouts,hooks,lib,types}`; copiar los tokens a
`src/index.css`; crear `.env.example` de ambos lados; `config.ts` con `VITE_API_URL`.
**Criterios:** `uv run` levanta la API y responde el health check; `npm run dev` levanta la
aplicación; la URL del backend se cambia solo en `.env`; los tokens se leen desde variables CSS.
**Depende de:** —

### [SZ-02](https://github.com/RamsesSzobotka/SzClient/issues/2) · Configuración centralizada del backend
**Estado:** cerrado · PR #26

**Objetivo:** una sola fuente de configuración para el backend.
**Alcance:** `core/config/` con `config.json` público (accesos de tools, MCP y proveedores), carga de
`.env` con Pydantic Settings, creación automática de directorios de datos, lista de exclusiones de
indexación y `.env.example` con las claves.
**Criterios:** cambiar una clave en `.env` altera el comportamiento sin tocar código; ningún secreto
aparece en `config.json`; las exclusiones cubren `.git`, `node_modules`, `.venv`, binarios y
secretos (`*.pem`, `*.key`, `.env*`).
**Depende de:** SZ-01

### [SZ-03](https://github.com/RamsesSzobotka/SzClient/issues/3) · Esquema de datos y migraciones
**Estado:** cerrado · PR #27

**Objetivo:** modelo de persistencia del MVP.
**Alcance:** Alembic con tablas de usuarios, preferencias de cliente y proveedores (credenciales
cifradas y asociados al usuario; Ollama local compartido); chats por usuario y mensajes con
`thinking`, estado de interrupción y modelo/proveedor por mensaje; workspaces y agentes compartidos,
estado del workspace activo, cambios con diff y solicitudes de autorización relacionadas con chat.
Las llamadas a herramientas se guardan en los mensajes, sin tabla independiente de ejecuciones.
**Criterios:** `alembic upgrade head` crea el esquema en vacío; existe una migración de prueba que
se revierte; los índices necesarios para consultas por chat y workspace están definidos.
**Depende de:** SZ-01

---

## Fase 1 — Backend

### [SZ-04](https://github.com/RamsesSzobotka/SzClient/issues/4) · Workspaces y rutas seguras
**Estado:** cerrado · PR #28

**Objetivo:** permitir que cada usuario inicie sesión y trabaje con los workspaces compartidos de
forma segura.
**Alcance:** registro, login, logout y consulta del usuario autenticado; contraseñas almacenadas como
hash; sesión revocable mediante cookie `HttpOnly` y tabla `user_sessions` (guardar solo el hash del
token); proteger las rutas autenticadas. CRUD de workspaces compartidos (crear, abrir, listar,
seleccionar, reconectar si se movió la carpeta, eliminar solo el registro), selección persistente
global del workspace activo, árbol de archivos y servicio de rutas que rechace destinos fuera de la
raíz tras resolver symlinks. Chats, preferencias y proveedores externos son por usuario; workspaces
y agentes son del equipo.
**Criterios:** credenciales nunca se guardan en claro ni se devuelven; login crea cookie `HttpOnly`,
`SameSite=Lax` y `Secure` según configuración HTTPS; logout revoca la sesión y borra la cookie; las
rutas protegidas responden 401 sin sesión; el workspace activo sigue siendo único y compartido;
`..`, rutas absolutas y symlinks salientes se rechazan; borrar un workspace no elimina sus archivos.
**Depende de:** SZ-02, SZ-03

### [SZ-05](https://github.com/RamsesSzobotka/SzClient/issues/5) · Proveedores de modelos
**Estado:** cerrado · PR #29

**Objetivo:** hablar con Ollama local y con proveedores cloud.
**Alcance:** interfaz común de proveedor (listar modelos, `num_ctx`, chat con streaming,
embeddings); implementación de Ollama vía HTTP; base para proveedores cloud; credenciales solo en
el backend.
**Criterios:** la lista de modelos distingue local y cloud; el streaming entrega tokens y thinking
separados; ningún secreto llega al frontend.
**Depende de:** SZ-02

**Nota (backend):** el CRUD de proveedores queda cerrado (`/providers`, credenciales cifradas,
Ollama local compartido de solo lectura, capacidades `supports_num_ctx`/`supports_think`). Siguen
pendientes el tool-calling y la interfaz de modelos y proveedores (SZ-18, SZ-19).

### [SZ-06](https://github.com/RamsesSzobotka/SzClient/issues/6) · Streaming SSE del chat
**Estado:** cerrado · PR #30

**Objetivo:** contrato de eventos entre backend y frontend.
**Alcance:** endpoint de chat que responde `text/event-stream` con los eventos `thinking`, `token`,
`tool`, `aprobacion`, `uso`, `aviso`, `fin` y `error`; cancelación por abort del cliente con
persistencia del turno parcial.
**Criterios:** los eventos llegan en el orden documentado; abortar el stream no deja el mensaje en
estado inconsistente; el turno interrumpido queda marcado.
**Depende de:** SZ-03, SZ-05

**Nota (backend):** el backend emite `thinking`, `token`, `uso`, `aviso`, `fin` y `error`; al arrancar
marca como `interrupted` los mensajes que quedaron en `streaming`. Los eventos `tool` y `aprobacion`
se emitirán desde el loop de herramientas (SZ-11), que usará la API de aprobaciones de SZ-09; su
consumo en la interfaz queda para SZ-15 y SZ-17.

### [SZ-07](https://github.com/RamsesSzobotka/SzClient/issues/7) · Chats e historial
**Estado:** cerrado · PR #31

**Objetivo:** conversaciones persistentes.
**Alcance:** crear, listar, renombrar y borrar chats; guardar mensajes con rol, contenido, thinking
y modelo; asociar chat con workspace; cálculo de uso de contexto; regenerar respuesta con el mismo
u otro modelo.
**Criterios:** el historial sobrevive a un reinicio; el uso de contexto coincide con tokens/`num_ctx`;
regenerar no duplica el mensaje anterior.
**Depende de:** SZ-03, SZ-06

### [SZ-08](https://github.com/RamsesSzobotka/SzClient/issues/8) · Herramientas sobre el workspace
**Estado:** cerrado · PR #32

**Objetivo:** operar con los archivos del proyecto de forma segura y trazable.
**Alcance:** listar, leer, escribir, editar, borrar, crear carpeta y buscar (por nombre y por
contenido); cada cambio se registra con acción, ruta y diff unificado; escritura atómica.
**Criterios:** toda ruta se valida contra la raíz del workspace; toda escritura queda registrada en
el historial de cambios con su diff; buscar por contenido funciona sobre el conjunto de archivos
permitidos.
**Depende de:** SZ-04

**Nota (backend):** los cambios aceptan un `chat_id` opcional y `GET /workspaces/{id}/changes` lo
devuelve; SZ-11 conecta las herramientas de archivos con el workspace del chat y registra los
cambios con ese chat. El panel de diffs sigue en SZ-16.

### [SZ-09](https://github.com/RamsesSzobotka/SzClient/issues/9) · Comandos con aprobación humana
**Estado:** cerrado · PR #34

**Objetivo:** ejecutar comandos solo con permiso explícito.
**Alcance:** herramienta de ejecución limitada a la raíz del workspace; solicitud de aprobación con
comando y directorio; aprobar o denegar; la aprobación vale solo para ese comando exacto; registro
trazable de la decisión.
**Criterios:** sin aprobación el comando no se ejecuta; un comando distinto genera una nueva
solicitud; la denegación devuelve un motivo al agente; todo queda en el historial de ejecuciones.
**Depende de:** SZ-04, SZ-06

**Nota (backend):** la herramienta `run_command` (`POST /chats/{chat_id}/commands`) crea la solicitud
y ejecuta solo con una aprobación exacta y sin consumir; `POST /authorizations/{id}/decision` la
resuelve. Cada intento queda como mensaje `tool` del chat. SZ-11 transmite los eventos `tool` y
`aprobacion`; la tarjeta de la interfaz sigue en SZ-17.

### [SZ-10](https://github.com/RamsesSzobotka/SzClient/issues/10) · Agentes
**Estado:** cerrado · PR #35

**Objetivo:** crear y administrar agentes especializados.
**Alcance:** CRUD de agentes con id, nombre, descripción, especialidad, system prompt, herramientas
permitidas, fecha y estado; creación a partir de una descripción en lenguaje natural (el modelo
propone la configuración y el usuario la confirma antes de guardarse).
**Criterios:** la descripción en lenguaje natural genera una configuración completa y editable; las
herramientas permitidas se validan contra las registradas; el CRUD funciona desde la API.
**Depende de:** SZ-03, SZ-05

**Nota (backend):** `GET/POST/PATCH/DELETE /agents` administra agentes y su system prompt en
Markdown; `POST /agents/proposals` genera una configuración editable con el modelo elegido.
`GET /agent-permissions` y `PUT /agents/{id}/permissions` permiten a la interfaz ver y cambiar las
herramientas de cada agente (incluidos los principales) sin tocar `config.json`. Las
tools del chat (`POST/PATCH/DELETE /chats/{chat_id}/agents...`) exigen un agente principal
habilitado y una aprobación exacta en `agent_authorization_requests`, resuelta con
`POST /agent-authorizations/{id}/decision`. Los subagentes no pueden recibir tools de administración
de agentes. Detalle en `backend/docs/agents.md`.

### [SZ-11](https://github.com/RamsesSzobotka/SzClient/issues/11) · Orquestación Plan y Build
**Estado:** cerrado · PR #36

**Objetivo:** ejecutar tareas con agentes Plan y Build y consultar sus ejecuciones.
**Alcance:** agentes principales Plan (solo lectura) y Build (escritura y comandos con aprobación);
loop de delegación a subagentes con límite de rondas; sin comunicación directa ni delegación
recursiva. Añadir una tabla `agent_runs` con agente, chat, ejecución padre opcional para subagentes,
estado, tarea, resultado/error e inicio/fin; la duración se deriva de las fechas. Las ejecuciones de
comandos no tienen tabla propia: se registran como llamadas/resultados de herramientas en los
mensajes del chat y sus autorizaciones.
**Criterios:** Plan no puede escribir ni ejecutar; Build puede hacerlo con aprobación; cada ejecución
de agente y su resultado es consultable por chat; subagentes se relacionan con su ejecución principal
sin comunicarse entre sí; comandos sin aprobación no se ejecutan y quedan trazados en el chat.
**Depende de:** SZ-08, SZ-09, SZ-10

**Nota (backend):** la migración `6f3a2c9d1e74` registra Plan y Build si no existen; `agent_id` en
`POST /chats/{id}/messages/stream` inicia el loop y `GET /chats/{id}/agent-runs[/{run_id}]` consulta
las ejecuciones y delegaciones. El límite es de tres delegaciones por ejecución principal; las
aprobaciones y llamadas de herramientas se transmiten por SSE y quedan asociadas al `agent_run_id`.

### [SZ-12](https://github.com/RamsesSzobotka/SzClient/issues/12) · MCP: definición y persistencia
**Estado:** cerrado · PR #37

**Objetivo:** que los servidores MCP se definan en un solo archivo, a mano o desde la aplicación.
**Alcance:** sección `mcp` en `core/config/config.json` con el formato `mcp.servers.<nombre>`
(`type: "local" | "remote"`, `command`, `cwd`, `environment`, `url`, `headers`, `disabled`,
`timeout`) y las sustituciones `{env:NOMBRE}` para secretos; validación de esquema; lectura con
detección de cambios externos (hash y fecha) y escritura atómica; API para listar, crear, editar y
eliminar servidores; pestaña MCP en el modal de configuración que llama a esa API.
**Criterios:** una definición escrita a mano y una creada desde la UI conviven en el mismo JSON;
un JSON inválido se rechaza sin sobrescribir el archivo; la API nunca devuelve el valor de un
secreto; el backend recarga solo cuando el archivo cambia.
**Depende de:** SZ-02

### [SZ-24](https://github.com/RamsesSzobotka/SzClient/issues/24) · MCP: conexión real y herramientas para los agentes
**Estado:** cerrado · PR #46

**Objetivo:** conectarse a los servidores MCP y exponer sus herramientas al agente.
**Alcance:** cliente MCP con transporte stdio para servidores `local` y Streamable HTTP para
`remote`; ciclo de vida de conexión (conectar, listar catálogo, desconectar, reconectar al cambiar
la configuración); registro de las herramientas con el nombre `<servidor>_<herramienta>`; estados
`connected`, `connecting`, `disabled` y `error` visibles en el API y en el panel de contexto;
respeto del perfil de permisos por agente.
**Criterios:** un servidor `local` arranca y ofrece herramientas invocables por el agente; uno
`remote` conecta por HTTP y expone su catálogo; un servidor deshabilitado no se conecta; si un
servidor cae, sus herramientas se retiran del catálogo y se informa el error; las herramientas MCP
de un agente que no las tiene permitidas no están disponibles.
**Depende de:** SZ-12, SZ-11

### [SZ-13](https://github.com/RamsesSzobotka/SzClient/issues/13) · RAG con ChromaDB
**Estado:** cerrado · PR #38

**Objetivo:** buscar en los documentos del workspace.
**Alcance:** indexación incremental con manifiesto de `mtime` y tamaño (se reindexa solo lo que
cambió); extracción de texto de PDF, DOCX y HTML; búsqueda por similitud en el índice del workspace,
disponible como herramienta para las ejecuciones de agentes del chat cuando el agente tiene permiso.
**Criterios:** reindexar un proyecto sin cambios no vuelve a embeber; los secretos y directorios
excluidos nunca se indexan; la búsqueda devuelve fragmentos con su origen.
**Depende de:** SZ-04, SZ-05

**Nota de alcance:** la búsqueda no consulta colecciones de memoria global ni por modelo; esas fuentes
quedan fuera de esta implementación.

---

## Fase 2 — Frontend

### [SZ-14](https://github.com/RamsesSzobotka/SzClient/issues/14) · Base del frontend y AppShell
**Estado:** cerrado · PR #39

**Objetivo:** estructura navegable con la identidad visual definida.
**Alcance:** tokens en `src/index.css` mapeados a Tailwind; `AppShell` con sidebar de nuevo chat,
historial desplazable, cabecera con selector de proyecto y toggle de contexto; ruta de trabajo
`/chat`; modal de configuración; `client.ts` con `VITE_API_URL` y cliente HTTP tipado con errores
normalizados.
**Criterios:** la app abre en español, tema oscuro y acento menta; un chat nuevo empieza sin proyecto;
el sidebar colapsa a 68px y conserva el estado; el modelo se selecciona desde el composer y los
agentes se administran en Configuración; no hay URLs hardcodeadas.
**Depende de:** SZ-01

### [SZ-15](https://github.com/RamsesSzobotka/SzClient/issues/15) · Chat
**Estado:** cerrado · PR #41

**Objetivo:** la pantalla principal conversacional.
**Alcance:** lista de mensajes con Markdown real; bloque Pensando con flecha `▶`/`▼`; burbujas de
carga animadas; composer en dos filas (modelo a la izquierda, uso de contexto a la derecha); envío y
parada; regenerar respuesta; toasts y estados de carga, vacío y error.
**Criterios:** el Markdown del modelo se renderiza con sus estructura, listas, tablas y código; el
HTML del modelo nunca se inyecta; el porcentaje de contexto se actualiza con el evento `uso`;
`Enter` envía y `Shift+Enter` añade línea.
**Depende de:** SZ-06, SZ-07, SZ-14

### [SZ-16](https://github.com/RamsesSzobotka/SzClient/issues/16) · Panel de contexto y diffs
**Estado:** cerrado · PR #44

**Objetivo:** visualizar el estado del proyecto.
**Alcance:** secciones Proyecto, Archivos cambiados, MCP/Herramientas y Subagentes; tarjetas con
`+n −n` que abren el modal de diff; selector de proyecto y acciones del proyecto.
**Criterios:** el panel se retrae y expande; las secciones vacías muestran un mensaje; el diff se
abre en modal con el contenido real del cambio.
**Depende de:** SZ-08, SZ-12, SZ-14

### [SZ-17](https://github.com/RamsesSzobotka/SzClient/issues/17) · Aprobación de comandos en la interfaz
**Estado:** cerrado · PR #42

**Objetivo:** resolver la autorización desde el chat.
**Alcance:** tarjeta sobre el composer con comando, directorio, nota de alcance y botones Aprobar y
Denegar; llega por el evento `aprobacion`; confirmación por toast al resolver.
**Criterios:** la tarjeta no bloquea la pantalla ni cubre el resto de la interfaz; el comando se ve
completo y es seleccionable; tras decidir, la tarjeta desaparece.
**Depende de:** SZ-09, SZ-15

### [SZ-18](https://github.com/RamsesSzobotka/SzClient/issues/18) · Configuración y workspaces
**Estado:** cerrado · PR #43

**Objetivo:** configuración y asociación de proyectos a conversaciones.
**Alcance:** modal de configuración fijo de dos paneles (General, Agentes, Modelos y proveedores,
MCP); selector de proyecto en el chat que asigna el proyecto a esa conversación; selector de carpeta
del sistema y acciones de abrir carpeta y reconectar workspace. No hay pantalla independiente de
workspaces.
**Criterios:** agregar una sección de configuración es agregar una entrada; las credenciales se
guardan en el backend y no se exponen; el selector permite elegir carpeta existente o crear una
nueva.
**Depende de:** SZ-04, SZ-05, SZ-14

### [SZ-19](https://github.com/RamsesSzobotka/SzClient/issues/19) · Administración de agentes y modelos
**Estado:** cerrado · PR #45

**Objetivo:** administrar agentes y elegir modelo.
**Alcance:** listado y editor de agentes dentro de Configuración; creación por descripción en
lenguaje natural con confirmación antes de guardar; selector de modelos agrupados en local y cloud
dentro del composer del chat. No hay pantalla independiente de agentes o modelos.
**Criterios:** la configuración propuesta por el modelo es editable antes de guardarse; el modelo
seleccionado en el composer se mantiene al cambiar de chat.
**Depende de:** SZ-10, SZ-14

---

## Fase 3 — Calidad y cierre

### [SZ-20](https://github.com/RamsesSzobotka/SzClient/issues/20) · Tests del backend
**Estado:** cerrado · PR #47

**Objetivo:** suite pytest que cubra lo crítico.
**Alcance:** tests de API, workspaces y rutas seguras, herramientas, aprobación de comandos,
historial, streaming y cliente de modelos; reutilizar la lista de casos del proyecto anterior como
base.
**Criterios:** existe un test para cada invariante de seguridad (escape de ruta, comando sin
aprobación, permisos por agente); la suite corre con `uv run pytest` en verde.
**Depende de:** SZ-11, SZ-13

### [SZ-21](https://github.com/RamsesSzobotka/SzClient/issues/21) · Tests del frontend
**Estado:** cerrado · PR #48

**Objetivo:** cubrir la interfaz crítica.
**Alcance:** definir primero el runner (Vitest + Testing Library o equivalente) y escribir tests de
componentes con lógica: composer, bloque Pensando, panel de contexto, modal de configuración y
tarjeta de aprobación.
**Criterios:** el runner está decidido y documentado; los estados de carga, error y vacío están
cubiertos.
**Depende de:** SZ-15, SZ-16, SZ-17 — requiere decidir el runner.

### [SZ-22](https://github.com/RamsesSzobotka/SzClient/issues/22) · Calidad continua
**Estado:** cerrado · PR #49

**Objetivo:** que nada roto llegue a `main`.
**Alcance:** GitHub Actions con lint (ruff), typecheck (mypy o pyright, tsc), tests y build del
frontend.
**Criterios:** el pipeline corre en cada PR a `main` y falla ante lint, tipos o tests rotos.
**Depende de:** SZ-20, SZ-21

### [SZ-23](https://github.com/RamsesSzobotka/SzClient/issues/23) · Documentación del MVP
**Estado:** en revisión · PR pendiente (dev → main): entrega en [`Documento-Final.md`](Documento-Final.md)

**Objetivo:** que el proyecto quede explicado y navegable.
**Alcance:** `docs/` general actualizado, `backend/docs/` y `frontend/docs/` con lo específico, READMEs
al día con comandos reales, y `docs/Ai-Development-log.md` completo.
**Criterios:** no hay documentación cruzada entre niveles; los comandos de los READMEs son los que
realmente funcionan; `architecture.md` refleja la estructura final.
**Depende de:** SZ-22
