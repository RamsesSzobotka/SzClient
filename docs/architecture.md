# Arquitectura del Proyecto SzClient

## Resumen General

Este documento describe la arquitectura del proyecto SzClient: un backend en **Python/FastAPI** que
concentra la lógica de negocio, la persistencia y los proveedores de modelos; un frontend en
**React/TypeScript** que solo consume la API HTTP; y `docs/` con la documentación general.

---

## Estructura Raíz del Proyecto

```
SzClient/
├── backend/                # Backend (Python)
│   ├── Main.py             # Punto de entrada de la aplicación
│   ├── alembic.ini         # Configuración de Alembic (migraciones en core/db/migrations/)
│   ├── pyproject.toml      # Dependencias y configuración de herramientas (uv)
│   ├── tests/              # Tests del backend (pytest)
│   ├── docs/               # Documentación exclusiva del backend (mcp.md, agents.md)
│   ├── models/             # Schemas Pydantic de entrada y salida de la API
│   ├── providers/          # Proveedores externos (ver README en providers/)
│   ├── core/               # Núcleo central del backend
│   │   ├── config/         # Configuraciones del backend (no sensibles)
│   │   │   ├── agents/     # Configuración de agentes
│   │   │   │   ├── mainAgents/ # Prompts de agentes principales (.md)
│   │   │   │   └── subAgents/  # Prompts de sub-agentes (.md)
│   │   │   └── config.json # Configuración pública: MCPs, proveedores, indexación
│   │   ├── db/             # SQLAlchemy, sesiones, migraciones y almacenamiento local
│   │   │   ├── base.py
│   │   │   ├── database.py
│   │   │   ├── models.py
│   │   │   ├── migrations/ # Migraciones de base de datos
│   │   │   └── storage/    # Almacenamiento (SQLite, Chroma, etc.)
│   │   └── security/       # Autenticación, cifrado y autorización
│   │       └── encryption.py
│   │
│   ├── utils/              # Funciones reutilizables/helpers
│   │   ├── formatters/     # Formateo de texto, fechas, etc.
│   │   └── helpers/        # Funciones auxiliares generales
│   │
│   ├── routes/             # Definición de rutas HTTP
│   │   └── *.py            # Archivos de rutas por recurso
│   │
│   ├── controllers/        # Comunicación con services + formateo respuestas HTTP
│   │   └── *.py            # Un controller por recurso/funcionalidad
│   │
│   └── services/           # Lógica de negocio
│       └── *.py            # Services que conectan a DB o a providers/otros services
│
├── frontend/               # Frontend (React + TypeScript + Tailwind)
│   ├── src/
│   │   ├── api/            # Cliente HTTP y un módulo por recurso del backend
│   │   ├── features/       # Dominios: chat, agents, workspaces, models
│   │   ├── components/     # UI genérica reutilizable
│   │   ├── layouts/        # Estructura visual compartida (AppShell)
│   │   ├── hooks/          # Hooks compartidos entre features
│   │   ├── lib/            # Utilidades puras y configuración (config.ts)
│   │   ├── types/          # Tipos de API; manuales actualmente
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── public/             # Assets estáticos
│   ├── docs/               # Documentación exclusiva del frontend (ui-spec.md, testing.md)
│   └── package.json
│
└── docs/                   # Documentación del proyecto
    ├── PRD.MD              # Requerimientos del producto (RF-01..RF-16)
    ├── architecture.md     # Este archivo
    ├── issues.md           # Backlog de issues y su estado
    ├── Ai-Development-log.md  # Registro de cambios realizados por IA
    ├── Documento-Final.md  # Documento de entrega del MVP
    └── specs/              # Outcome, reglas de negocio, API y criterios de aceptación
```

Las carpetas que aún no existen se implementarán respetando esta estructura. `backend/` es la raíz
del paquete Python: no se usa una carpeta `src/` intermedia porque el backend se ejecuta como
aplicación propia desde `Main.py`, no como paquete distribuible.

---

## Responsabilidades por Capa

### Core (`core/`)

| Carpeta | Responsabilidad |
|---------|-----------------|
| `config/` | Configuraciones públicas y sensibles del backend. `config.json` contiene servidores MCP y exclusiones de indexación; no se versiona (está en `.gitignore`) y se crea con el esqueleto por defecto si falta. Pydantic Settings carga `.env`, crea los directorios locales y resuelve sustituciones `{env:NOMBRE}` sin guardar secretos en el JSON público. |
| `config/agents/mainAgents/` | Prompts en Markdown de los agentes principales. |
| `config/agents/subAgents/` | Prompts en Markdown de los sub-agentes (usados por agentes principales). |
| `db/` | Modelos SQLAlchemy, sesiones, migraciones Alembic y almacenamiento local (SQLite, Chroma). |
| `security/` | Autenticación por cookie de sesión revocable (token aleatorio con hash persistido), encriptación y autorización/verificación de accesos. |

### Models (`models/`)

Schemas Pydantic (`ChatModel.py`, `ProviderModel.py`, `UserModel.py`, `WorkspaceModel.py`) que validan
y serializan los cuerpos de request y response de la API. Viven en el borde HTTP: no son modelos ORM,
no acceden a la base de datos y no contienen lógica de negocio. Los modelos ORM están en
`core/db/models.py`.

### Providers (`providers/`)

Ver `providers/README.MD` para detalles. Contiene integraciones con servicios externos.
No ejecuta lógica de negocio ni accede a la base de datos.

Cada implementación declara sus capacidades (`supports_num_ctx`, `supports_think`); el Chat Service
solo envía esas opciones al proveedor que las admite, así que los proveedores cloud las ignoran. El
registry descarta los proveedores habilitados con configuración incompleta o credenciales ilegibles,
los expone como `skipped_providers` y el stream los informa con un evento `aviso`.

### Utils (`utils/`)

Funciones puras reutilizables: formateo, validación, helpers genéricos. Sin lógica de negocio.

### Routes (`routes/`)

**Solo** definen rutas HTTP. Delegan a controllers. No contienen lógica de negocio.

### Controllers (`controllers/`)

- Reciben request de routes
- Llaman a services
- Formatean respuesta HTTP con código de estado apropiado
- No contienen lógica de negocio compleja

### Services (`services/`)

**Lógica de negocio real.** Dos tipos:
- **DB Services**: Conectan directamente a `core/db/`
- **Provider Services**: Conectan a `providers/` u otros services

No importan FastAPI: `ChatService` recibe `is_disconnected` como callback y el controller resuelve
las respuestas HTTP. Chats y workspaces también pasan por controller, sin lógica en la ruta.
`WorkspaceIndexService` conserva en SQLite el manifiesto por archivo/modelo, usa los proveedores
para generar embeddings y persiste los fragmentos en colecciones Chroma separadas por workspace y
modelo. La indexación aplica las exclusiones de `core/config/config.json`. `McpClientService`
mantiene las conexiones MCP del proceso, reconcilia la configuración vigente, arma el catálogo de
cada servidor y ejecuta sus herramientas con los permisos del agente que llama. `AttachmentService`
guarda los archivos subidos, valida dueño, tipo y tamaño, y entrega al chat el contenido que viaja al
proveedor (texto extraído o imagen en base64).

### Frontend (`frontend/`)

Capa visual. Solo consume la API HTTP del backend; no accede a base de datos, proveedores ni
APIs externas, y no contiene lógica de negocio.

| Carpeta | Responsabilidad |
|---------|-----------------|
| `src/api/` | Cliente HTTP único (`client.ts`) y un módulo por recurso: `agents.ts`, `workspaces.ts`, `models.ts`, `chat.ts`, `attachments.ts`, `mcp.ts`. |
| `src/features/` | Una carpeta por dominio (`chat/`, `context/`, `agents/`, `workspaces/`, `models/`, `mcp/`, `documents/`). Cada feature agrupa sus componentes; consume API desde `src/api/` y usa tipos de `src/types/`. |
| `src/components/` | UI genérica y reutilizable (botones, modales, estados vacíos). Sin llamadas a la API. |
| `src/layouts/` | Estructura visual compartida entre pantallas (`AppShell`: navegación + área de contenido). |
| `src/hooks/` | Hooks reutilizables entre features (aprobaciones, streaming). |
| `src/lib/` | Funciones puras y configuración. `config.ts` es el **único** archivo que lee variables de entorno; el resto importa `config`. |
| `src/types/` | Tipos de la API mantenidos manualmente; generarlos desde `/openapi.json` queda pendiente. |

**Stack del frontend:** Vite, React, TypeScript, Tailwind CSS y React Router (ruta `/chat`; la
configuración se presenta en un modal). El estado se gestiona actualmente con hooks de React; los
tipos de API se mantienen manualmente. TanStack Query, Zustand y la generación con
`openapi-typescript` quedan pendientes.

**Aislamiento entre features:** una feature nunca importa de otra feature; lo compartido sube a
`components/`, `hooks/` o `lib/`.

---

## Flujo de Request

```
Request → Routes → Controllers → Services → (DB / Providers / Otros Services)
                                    ↓
                              Response ← Controllers ← Routes
```

---

## Flujo del Frontend

```
Usuario → Feature (componente) → Hook de React → src/api/<recurso>.ts
                                                              ↓
                                            src/api/client.ts → API HTTP del backend
```

1. La ruta (`App.tsx` / React Router) monta la feature correspondiente dentro del `AppShell`.
2. El componente renderiza estado y dispara acciones; no llama a `fetch` directamente.
3. Los hooks de React coordinan la carga y el estado; cada módulo de `src/api/` encapsula las
   llamadas HTTP del recurso.
4. `client.ts` centraliza la URL base (`VITE_API_URL`), los headers y la normalización de errores.
5. Los tipos de request/response viven en `src/types/` y se mantienen manualmente; generarlos desde
   el OpenAPI queda pendiente.

---

## Streaming (SSE)

El chat y las ejecuciones de agentes se transmiten con **Server-Sent Events** (`text/event-stream`).
La petición es un `POST` con cuerpo (chat, modelo, workspace), por lo que el cliente consume el
stream con `fetch` + `ReadableStream` leyendo los frames `event:`/`data:`.
El endpoint de chat es `POST /chats/{chat_id}/messages/stream`; requiere la sesión del usuario y
persiste el mensaje del usuario junto con la respuesta parcial o completa del asistente.

Tipos de evento (contrato backend ↔ frontend):

| Evento | Contenido | Estado | Destino en la interfaz |
|---|---|---|---|
| `agent_run` | ID, agente, ejecución padre y estado | Implementado (SZ-11) | Estado del agente/subagente |
| `thinking` | Fragmento del razonamiento del modelo | Implementado | Bloque **Pensando** dentro de la burbuja |
| `token` | Fragmento de texto de la respuesta | Implementado | Burbuja del asistente (Markdown) |
| `tool` | Inicio (`running`) y fin de la herramienta, con llamada y resultado | Implementado (SZ-11) | Pensando y panel de contexto (MCP y subagentes) |
| `aprobacion` | Tipo (comando, borrado o agente), identificador, ejecución y datos exactos de la acción; en agentes incluye `agent` con la configuración propuesta (`null` al eliminar) | Implementado (SZ-11); tarjeta en SZ-17 | Tarjeta de aprobación sobre el composer |
| `uso` | Tokens usados, `num_ctx` y porcentaje | Implementado | Indicador de contexto del composer |
| `aviso` | `{"tipo","mensaje"}`; no fatal, p. ej. proveedor omitido | Implementado | Banner o toast |
| `fin` | Identificador del mensaje y estado final | Implementado | Cierre del stream y persistencia |
| `error` | Mensaje controlado en español | Implementado | Toast y burbuja de error |

`uso` solo informa contadores reales del proveedor; si no los entrega, los valores van en `null`.
`error` envía un mensaje controlado en español, sin credenciales del proveedor: los errores HTTP o
eventos SSE del proveedor aportan su detalle en JSON acotado (con la API key oculta) y los timeouts
indican el tiempo transcurrido y sugieren reintentar u otro modelo. El backend persiste en el
mensaje del asistente ese texto (y, si el turno llevaba adjuntos, la aclaración de que el modelo
puede no aceptarlos) para que la burbuja explique el fallo en lugar de quedar vacía; los fallos
inesperados usan un mensaje genérico y su traza queda en el log del backend.

Orden habitual: `agent_run` → `thinking`/`token` → `tool`/`aprobacion` (si aplica) → `uso` → `fin`.
Los eventos `aviso` pueden aparecer al inicio. Las ejecuciones principales aceptan `agent_id` en el
cuerpo de `POST /chats/{chat_id}/messages/stream`; sin ese campo se conserva el stream de texto
existente.

- Cancelación: el cliente aborta la lectura; el backend persiste el turno parcial y lo marca como
  interrumpido.
- Aprobaciones: el stream emite `aprobacion` y espera la decisión del dueño del chat por la API
  existente (SZ-09, ver *Herramientas y ejecución de comandos*). El comando aprobado es el exacto y,
  si cambia, se emite una nueva solicitud.
- Las rutas exactas se fijan en la especificación del backend; este documento define el contrato
  de eventos.

---

## Adjuntos del chat

Un mensaje puede llevar archivos. La subida va aparte del stream: `POST /attachments` (multipart)
guarda el archivo en `data/attachments/<usuario>/`, responde con su `id` y el envío lo referencia en
`attachment_ids` de `POST /chats/{chat_id}/messages/stream`. Así el usuario puede subir antes de que
exista el chat, quitar el adjunto (`DELETE /attachments/{id}`, sólo si aún no se envió) y el stream no
necesita multipart. `GET /attachments/{id}` sirve el archivo y exige ser su dueño.

- `GET /attachments` lista los adjuntos del usuario; `DELETE /attachments` borra todos los suyos y
  `DELETE /attachments/{id}?force=true` permite borrar uno ya enviado. El modal **Documentos** del
  sidebar usa esas rutas para previsualizar, adjuntar a otro chat o eliminar sin dejar huérfanos.
- `POST /attachments/{id}/reuse` deja un adjunto guardado como pendiente para enviarlo en otro chat.
- La subida compara el SHA-256 con los archivos ya guardados del mismo usuario y tamaño: si el
  contenido es idéntico reutiliza la fila existente (y la deja pendiente), sin duplicar el disco.
- Antes de enviarse, el adjunto no tiene chat (`attachments.chat_id` nulo); al enviarse se vincula y
  queda registrado en `metadata_json.attachments` del mensaje de usuario, de donde la interfaz toma
  el preview del historial.
- Límites: hasta 5 archivos y 20 MB por archivo; imágenes `png/jpeg/webp/gif` y documentos de texto
  (`txt`, `md`, `csv`, `json`, `log`, `html`, `pdf`, `docx`, código y similares).
- Al proveedor, `ProviderMessage.images` transporta las imágenes como data URL (`data:<mime>;base64,`):
  Ollama recibe el base64 en `images` del mensaje y los proveedores compatibles OpenAI lo reciben como
  partes `text` + `image_url`. El resto de documentos se extrae a texto con el mismo lector que usa
  el índice semántico y se agrega al turno del usuario dentro de `<archivo nombre="...">`.

---

## Herramientas y ejecución de comandos

Las herramientas del agente operan sobre el workspace del chat: toda ruta se valida contra la raíz
(SZ-04) y las escrituras quedan registradas en `workspace_changes` con el `chat_id` de la conversación.
Cada registro guarda además el contenido previo del archivo (`before_content`) y una marca `kept`, lo
que permite deshacer un archivo o todos los cambios del chat y mantener el resto como base de una
sesión nueva. El panel de contexto agrupa esos cambios por archivo y filtra por `chat_id`, no por
workspace completo. La ejecución de comandos es una herramienta **aparte**, `run_command`, nunca
implícita en las herramientas de archivos:

| Herramienta | Endpoint | Efecto |
|---|---|---|
| Archivos (`list_files`, `read_file`, `write_file`, ...) | `/workspaces/{id}/...` | Cambios con diff; escribir, crear y mover sin aprobación |
| `delete_file` | Servicio de herramientas | Solo con autorización explícita del usuario |
| `run_command` desde el agente | Servicio `CommandService` | Ejecuta solo con aprobación humana; con `background=true` lanza el proceso y responde de inmediato |
| `command_status`, `stop_command` | Servicio `CommandService` | Consultan o detienen un proceso en segundo plano del chat |

Solo `delete_file` pide autorización: el borrado es irreversible y el diff del historial no basta
para revisarlo antes. Reutiliza el mecanismo de aprobación de `run_command`; los endpoints HTTP del
workspace no cambian.

`search_documents` consulta el índice semántico del workspace asociado al chat y está disponible
para las ejecuciones de agentes que tienen permiso para usarla. Los turnos de chat sin agente no
invocan herramientas. La búsqueda no incluye colecciones de memoria global ni por modelo; si el
workspace aún no se indexó, la herramienta informa que no hay índice disponible.

`run_command` recibe `command`, `cwd` (relativo a la raíz del workspace; `.` por defecto) y
`background` (booleano, `false` por defecto).

1. Sin aprobación previa devuelve `pending_approval` y crea una fila en `authorization_requests`; el
   comando **no** se ejecuta. Repetir la misma llamada devuelve la solicitud pendiente existente.
2. La aprobación se resuelve con `POST /authorizations/{id}/decision`
   (`{"approved": bool, "reason": str | null}`); solo el dueño del chat puede resolverla.
3. La aprobación vale para ese comando y directorio exactos y se consume en una sola ejecución. Una
   segunda llamada idéntica crea una solicitud nueva; un comando distinto también.
4. Una denegación no ejecuta nada y devuelve `denied` con `denial_reason` al agente.
5. Cada intento deja un mensaje `tool` en el chat con comando, directorio, resultado, código de
   salida y duración; la decisión queda en `authorization_requests` (`status`, `denial_reason`,
   `decided_at`, `consumed_at`) y se asocia a `agent_run_id`.

El `cwd` se limita a la raíz del workspace, pero el comando se ejecuta con el shell del sistema: no
es un sandbox. El control de riesgo es la aprobación humana. La salida se trunca a 20 000 caracteres
y cada ejecución tiene un límite de 120 segundos.

Con `background=true` la aprobación sigue siendo obligatoria, pero el comando se lanza con
`subprocess.Popen` sin esperar y devuelve `status: "background"` con `process_id` y `pid`. El
registro de procesos vive en memoria en `CommandProcessService`, aislado por `chat_id`, con
identificadores aleatorios no reutilizables; la salida se captura en un archivo temporal fuera del
workspace. `command_status` devuelve estado (`running`/`exited`), código de salida y salida
truncada; `stop_command` detiene el proceso y su árbol (`taskkill /T /F` en Windows, grupo de
procesos en POSIX). El estado `background` viaja en el evento SSE `tool` y en `metadata_json.result`
del mensaje `tool`; la interfaz lo muestra con un indicador azul. Al eliminar un chat o detener el
backend se detienen sus procesos y se limpian los temporales.

---

## Agentes

Los agentes se guardan en `agents` + `agent_configs` y son compartidos por el equipo. El system
prompt vive en Markdown (en inglés) bajo `core/config/agents/` y la columna `prompt_path` guarda su
ruta relativa. El prompt describe rol y límites y no lista herramientas: el catálogo
(`services/ToolCatalog.py`, con nombre, descripción y esquema JSON) es la única fuente, y
`allowed_tools` de `agent_configs` decide qué herramientas recibe cada agente y `use_mcp`, si recibe
las de todos los servidores MCP. Las herramientas MCP se exponen como `<servidor>_<herramienta>` y
no piden aprobación: los permisos del agente son el control de acceso. La migración de
SZ-11 crea Plan y Build si esos nombres no existen; Plan queda limitado en el backend a lectura y
búsqueda aunque su configuración solicite herramientas adicionales, y no recibe herramientas MCP. Un subagente no puede incluir
`propose_agent`, `create_agent`, `update_agent`, `delete_agent` ni `delegate_task`, ni el comodín `*`.
Antes de empezar, Plan y Build consultan `list_agents` y delegan en el subagente que mejor encaje;
esperan su resultado, lo muestran y no repiten el trabajo delegado. Si ninguno encaja, lo hacen ellos.

| Operación | Endpoints | Aprobación |
|---|---|---|
| CRUD directo (usuario) | `/agents`, `/agents/{id}` | No; el guardado de la interfaz es la confirmación |
| Ver permisos | `GET /agent-permissions` | No; devuelve agentes, tools y el catálogo |
| Cambiar permisos | `PUT /agents/{id}/permissions` | No; devuelve qué tools se agregaron y quitaron |
| Propuesta desde lenguaje natural | `POST /agents/proposals` | No guarda nada |
| Ejecutar un agente | `POST /chats/{chat_id}/messages/stream` con `agent_id` | Según herramienta |
| Listar ejecuciones | `GET /chats/{chat_id}/agent-runs` | No |
| Consultar ejecución | `GET /chats/{chat_id}/agent-runs/{run_id}` | No |
| Crear, editar o eliminar subagente desde el chat | `POST /chats/{chat_id}/agents`, `PATCH`/`DELETE /chats/{chat_id}/agents/{id}` | Sí, exacta y de un solo uso |

La propuesta usa el proveedor/modelo elegido y devuelve una configuración editable (nombre,
descripción, especialidad, system prompt y herramientas); el usuario la revisa y la guarda con el
CRUD directo. Un agente principal entrevista al usuario sobre los permisos necesarios, recomienda el
mínimo privilegio y muestra el borrador con `propose_agent` antes de usar `create_agent`. Las
operaciones del chat siguen el patrón de `run_command`: crean una fila en
`agent_authorization_requests`, se resuelven con `POST /agent-authorizations/{id}/decision` (con
`agent` opcional para aprobar una configuración editada) y se consumen en la siguiente llamada
idéntica. El detalle de la API está en
[`backend/docs/agents.md`](../backend/docs/agents.md).

Cada `agent_run` conserva agente, chat, tarea, resultado/error, estado, fechas y un `parent_run_id`
opcional; la duración se calcula a partir de las fechas. Un agente principal puede delegar como
máximo tres veces por ejecución; cada subagente recibe solo tarea y contexto explícito y no puede
delegar recursivamente. Las llamadas y resultados de herramientas se guardan como mensajes `tool` con
su nombre, estado, argumentos y resultado; las solicitudes de comando y administración guardan el
`agent_run_id` asociado. Cada subagente conserva además su `thinking` acumulado.

---

## Configuración Centralizada

Toda configuración tiene **un solo punto de lectura**. Ningún archivo lee variables de entorno ni
define URLs por su cuenta: se importa el objeto de configuración del lado correspondiente.

| Dato | Único lugar de definición | Único lugar de lectura |
|---|---|---|
| URL y puerto de la API, secretos | `backend/.env` | `backend/core/config/` |
| Accesos de agentes (tools y uso de MCP) | Tablas `agent_configs` (`allowed_tools`, `use_mcp`) | `backend/services/AgentService.py` |
| Catálogo de herramientas y servidores MCP | `backend/services/ToolCatalog.py` y `backend/core/config/config.json` (`mcp`) | `backend/services/ToolCatalog.py`, `backend/services/McpClientService.py`, `backend/core/config/` |
| URL del backend en el cliente | `frontend/.env` (`VITE_API_URL`) | `frontend/src/lib/config.ts` |

Reglas:

1. El valor se cambia en `.env`; el código no se toca.
2. `.env` nunca se versiona. Se versiona `.env.example` con las claves y valores de referencia.
3. En el frontend solo `src/lib/config.ts` usa `import.meta.env`. Ningún otro archivo lee variables
   de entorno ni escribe una URL hardcodeada.
4. Las variables `VITE_*` terminan en el bundle del navegador: nunca contienen secretos. Las
   credenciales de proveedores viven solo en el backend.
5. Si una configuración nueva aplica a ambos lados, se define una clave por lado en su `.env`;
   no se comparte un archivo entre backend y frontend.

```ts
// frontend/src/lib/config.ts — único lector de entorno en el cliente
export const config = {
  apiUrl: import.meta.env.VITE_API_URL,
} as const;
```

```ts
// frontend/src/api/client.ts
import { config } from "../lib/config";

const response = await fetch(`${config.apiUrl}/api/agents`);
```

---

## Persistencia relacional

SQLite es la base relacional principal; SQLAlchemy define los modelos y Alembic administra las
migraciones desde `backend/core/db/migrations/`. La base predeterminada está en
`backend/core/db/storage/szclient.db`, configurable mediante `SQLITE_PATH`.

| Tabla | Propiedad y relaciones |
|---|---|
| `users` | Cuenta de inicio de sesión; almacena `password_hash`, nunca la contraseña en texto plano. |
| `user_sessions` | Sesiones revocables por usuario; almacena únicamente el hash SHA-256 del token, vencimiento y fecha de revocación. |
| `user_settings` | Configuración del cliente por usuario. |
| `providers` | Proveedores externos pertenecen a un usuario; el alta cloud permite OpenCode Zen, NVIDIA y Ollama Cloud con endpoints definidos por el backend. Solo Ollama local puede tener propietario nulo y hay como máximo un registro compartido. `api_key_encrypted` contiene el valor cifrado. |
| `workspaces`, `workspace_state` | Recursos compartidos del equipo y su workspace activo; no se asocian a usuarios. |
| `workspace_index_files` | Manifiesto de indexación por workspace, archivo y modelo (`file_size`, `modified_at_ns`); evita reembeber archivos sin cambios. |
| `chats` | Pertenece a un usuario; puede conservar el workspace asociado. No fija proveedor ni modelo. El borrado es lógico: `deleted_at` lo oculta del listado sin eliminar sus mensajes. |
| `messages` | Historial ordenado por chat; cada respuesta puede guardar proveedor/modelo, `thinking` y estado `interrupted`. Las llamadas y resultados de herramientas quedan en mensajes `tool`. Los adjuntos del turno se listan en `metadata_json.attachments`. |
| `attachments` | Archivo subido por el usuario: nombre, mime, tamaño y ruta en disco. `chat_id` es nulo hasta que viaja en un mensaje y se reutiliza al adjuntarlo a otro chat; el archivo sólo es accesible para su dueño y se deduplica por contenido. |
| `agent_runs` | Ejecuciones Plan/Build y subagentes; conserva agente, chat, padre opcional, estado, tarea, resultado/error, razonamiento (`thinking`) e inicio/fin. La duración se deriva de las fechas. |
| `workspace_changes` | Diff y acción por ruta, workspace y chat opcional. |
| `agents`, `agent_configs` | Agentes compartidos por el equipo y permisos por agente: `allowed_tools` se valida contra el catálogo de herramientas registradas y `prompt_path` apunta al system prompt en Markdown. Solo los agentes principales administran subagentes. |
| `authorization_requests` | Comando exacto, directorio y decisión asociados al chat, llamada de herramienta y ejecución; `consumed_at` marca la aprobación ya usada. |
| `agent_authorization_requests` | Acción (`create`, `update`, `delete`), subagente objetivo, configuración propuesta y ejecución asociados al chat; mismo ciclo de aprobación y consumo que los comandos. |

El proveedor/modelo se registra por mensaje del asistente para permitir cambiar de modelo dentro de
un chat sin perder mensajes previos como contexto. Las solicitudes de autorización tienen una tabla
propia porque deben poder resolverse de forma independiente. `agent_runs` conserva las ejecuciones
de agentes; no hay una tabla separada para ejecuciones de comandos, cuyas llamadas y resultados
quedan en los mensajes del chat.

Las claves de proveedores externos se cifran con Fernet usando `PROVIDER_ENCRYPTION_KEY` de
`backend/.env`; la clave maestra no se guarda en SQLite ni se envía al frontend. No cambiarla sin
volver a cifrar las credenciales existentes. La URL de Ollama se mantiene en la configuración local
del backend.

---

## Convenciones

1. **Separación estricta**: Controllers no acceden a DB directamente; usan services.
2. **Config centralizada**: `core/config/config.json` para servidores MCP, proveedores e indexación, con el formato de MCP documentado en `backend/docs/mcp.md`. Un servidor MCP puede definirse a mano en ese archivo o desde la pestaña MCP de la aplicación: ambas vías escriben el mismo JSON.
3. **Prompts en Markdown**: Agents y sub-agents en `.md` dentro de `core/config/agents/`, escritos en inglés. El prompt describe rol y límites; nunca lista herramientas, porque se inyectan desde la configuración del agente.
4. **Permisos de agentes**: `allowed_tools` y `use_mcp` viven en `agent_configs` y se editan por API (`PUT /agents/{id}/permissions`), no en `config.json`. `use_mcp` es un booleano: true da acceso a todos los servidores MCP configurados y false a ninguno. El catálogo de herramientas (nombre, descripción, esquema) vive en `services/ToolCatalog.py`; los servidores MCP disponibles se leen de `config.json`.
5. **Variables sensibles**: Solo en `.env`, nunca en `config.json` ni código.
6. **Services puros**: Sin dependencias de framework HTTP; testables aisladamente.
7. **Frontend sin lógica de negocio**: solo renderiza estado y envía acciones a la API.
8. **Validación en el backend**: las validaciones del cliente son apoyo de UX, nunca autoridad.
9. **Idioma de la interfaz**: todo texto visible para el usuario final en español.
10. **Configuración centralizada**: cada valor se define en su `.env` y se lee desde un único
    módulo (`core/config/` en backend, `src/lib/config.ts` en frontend). Sin URLs ni rutas
    hardcodeadas.

---

## Estado

El MVP está implementado de punta a punta. Detalle y criterios por issue en [`issues.md`](issues.md);
entrega y comparación con el diseño original en [`Documento-Final.md`](Documento-Final.md).

| Área | Estado |
|---|---|
| Estructura, configuración centralizada y entornos | Hecho |
| Base del frontend, AppShell, chat, panel de contexto, configuración y agentes | Hecho (SZ-14..SZ-19) |
| Esquema de base de datos y migraciones Alembic | Hecho (SZ-03) |
| Autenticación, workspaces y rutas seguras | Hecho (SZ-04) |
| Proveedores Ollama, OpenCode Zen, NVIDIA y Ollama Cloud | Hecho (SZ-05, SZ-18); Ollama continúa siendo local y compartido |
| Chats, historial, streaming SSE y adjuntos | Hecho (SZ-06, SZ-07, SZ-15, #50) |
| Herramientas de archivos del workspace y panel con diffs | Hecho (SZ-08, SZ-16) |
| Comandos con aprobación (`run_command`) | Hecho (SZ-09, SZ-17) |
| Agentes y orquestación Plan / Build | Hecho (SZ-10, SZ-11, SZ-19, SZ-24) |
| MCP | Hecho (SZ-12, SZ-24): conexión local stdio y remota Streamable HTTP, catálogo, estados y `use_mcp` por agente |
| RAG con ChromaDB | Hecho (SZ-13): manifiesto incremental SQLite, extractores y búsqueda semántica en el workspace |
| Pruebas automatizadas y CI | Hecho (SZ-20..SZ-22): 193 tests de backend, 40 de frontend y CI con lint, tipos, tests y build |
