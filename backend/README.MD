# SzClient — Backend

Servicio Python/FastAPI. Concentra la lógica de negocio, la persistencia, los proveedores de modelos
y las herramientas de archivos y comandos. Se consume **solo** mediante su API HTTP.

## Tecnologías

| Área | Tecnología |
|---|---|
| Lenguaje | Python |
| Framework | FastAPI |
| Gestión de dependencias | uv |
| ORM | SQLAlchemy |
| Migraciones | Alembic |
| Base de datos | SQLite |
| Búsqueda vectorial | ChromaDB |
| Modelos locales | Ollama |
| Modelos cloud | APIs externas compatibles |

## Estructura

La estructura y las responsabilidades por capa están en
[`docs/architecture.md`](../docs/architecture.md). Ese documento es la fuente de verdad: no crear
carpetas ni capas nuevas sin actualizarlo y sin aprobación previa.

Punto de entrada actual: `Main.py`.

## Comandos

```bash
uv sync                                    # instalar dependencias desde el lockfile
uv add <paquete>                           # agregar dependencia
uv run uvicorn Main:app --reload           # arrancar el servidor en http://127.0.0.1:8000
uv run alembic upgrade head                # aplicar migraciones
uv run pytest                              # ejecutar tests
```

Comprobación del servidor: `GET http://127.0.0.1:8000/health` responde `200` con
`{"status": "ok"}`.

## Puesta en marcha

Al iniciar, la aplicación ejecuta `alembic upgrade head` y marca como `interrupted` los mensajes que
quedaron en `streaming`. `STARTUP_TASKS_ENABLED=false` desactiva ambos pasos; conviene en tests o
cuando el esquema se migra por fuera. Los timeouts de proveedores se ajustan con `OLLAMA_TIMEOUT` y
`CLOUD_PROVIDER_TIMEOUT` (segundos).

Variables de entorno: copiar `.env.example` a `.env` y ajustar los valores. `.env` no se versiona.
La configuración pública está en `core/config/config.json` (local, fuera de git; si no existe se crea
automáticamente con el esqueleto por defecto al arrancar); los secretos se mantienen fuera de ese
archivo y se pueden referenciar con `{env:NOMBRE}`. Al iniciar la aplicación se crean los
directorios de datos, SQLite y Chroma configurados por variables de entorno.

## Autenticación y workspaces

Aplicar las migraciones con `uv run alembic upgrade head` antes del primer arranque. La API ofrece
`POST /auth/register`, `POST /auth/login`, `POST /auth/logout` y `GET /auth/me`. Registro y login
crean una cookie de sesión `HttpOnly`, `SameSite=Lax`; la base de datos conserva solo el hash del
token. Configurar `SESSION_COOKIE_SECURE=true` cuando la API se sirve sobre HTTPS. La cookie expira
según `SESSION_MAX_AGE_SECONDS` (7 días por defecto).

Las rutas `/workspaces` requieren sesión. Permiten listar y registrar carpetas existentes, abrir y
seleccionar el workspace global activo, reconectar una carpeta movida, consultar el contenido
inmediato de una carpeta mediante `GET /workspaces/{id}/tree?path=...` y eliminar el registro sin
borrar los archivos. `path` en el árbol debe ser relativo; se rechazan `..`, rutas absolutas y
symlinks que resuelvan fuera de la raíz del workspace.

Las operaciones de archivos autenticadas usan rutas relativas al workspace:

- `GET /workspaces/{id}/files?path=...` lista una carpeta; `GET /workspaces/{id}/file?path=...`
  lee un archivo UTF-8.
- `PUT /workspaces/{id}/file` crea o reemplaza contenido; `PATCH /workspaces/{id}/file` sustituye
  una coincidencia exacta y única (`old_text` por `new_text`).
- `DELETE /workspaces/{id}/file?path=...` borra un archivo; `POST /workspaces/{id}/directories`
  crea una carpeta cuyo padre ya existe.
- `GET /workspaces/{id}/search?query=...` busca por contenido (`mode=content`, predeterminado),
  por nombre (`mode=name`) o ambos (`mode=both`), sin distinguir mayúsculas. Devuelve hasta 100
  coincidencias por defecto (ajustable con `limit`, máximo 500); `truncated` indica si hubo más.
- `POST /workspaces/{id}/index?model_id=...` indexa los documentos permitidos y actualiza el
  manifiesto SQLite usando tamaño y `mtime` de alta resolución; no vuelve a embeber archivos sin
  cambios. `GET /workspaces/{id}/semantic-search?query=...&model_id=...` devuelve los fragmentos
  más similares del workspace y, si contienen datos, de las colecciones global y de memoria del
  modelo, con origen y distancia. Los embeddings se guardan en colecciones Chroma separadas por modelo.
  `GET /workspaces/{id}/changes` consulta el historial de acciones y diffs.

Las escrituras son atómicas y solo se confirman si también se registra su cambio. Las operaciones
rechazan rutas fuera de la raíz, symlinks y archivos excluidos por `indexing` en
`core/config/config.json`. La indexación extrae texto plano UTF-8, PDF, DOCX y HTML de hasta 1 MB.
Las exclusiones configuradas prevalecen; el JSON actual permite indexar PDF y DOCX.

La API autenticada `/chats` permite crear y listar conversaciones, actualizar su título y workspace,
eliminar conversaciones y consultar `GET /chats/{id}/messages`. Cada mensaje conserva rol,
contenido, thinking, estado y modelo. `POST /chats/{id}/messages/stream` guarda un turno nuevo;
`POST /chats/{id}/messages/{message_id}/regenerate` regenera la última respuesta sin volver a crear
el mensaje del usuario. El evento `uso` informa tokens y porcentaje solo cuando el proveedor entrega
contadores reales; si el proveedor no los ofrece, esos valores quedan como `null`. El streaming separa
texto y thinking, y mantiene cada turno en el historial; el contrato de eventos está en
[`docs/architecture.md`](../docs/architecture.md).

`POST /chats/{id}/messages/stream` acepta `agent_id` para ejecutar Plan o Build. Las ejecuciones y
delegaciones quedan en `agent_runs`, se listan con `GET /chats/{id}/agent-runs` y se consultan por
`GET /chats/{id}/agent-runs/{run_id}`. Plan se restringe en el backend a herramientas de solo lectura;
Build puede usar las herramientas configuradas y `run_command` espera una aprobación explícita. Los
eventos SSE `agent_run`, `tool` y `aprobacion` describen ese flujo. Los subagentes reciben una tarea
aislada, se vinculan a la ejecución principal y no pueden delegar; cada ejecución principal admite
hasta tres delegaciones.

Los modelos se guardan por mensaje, no por chat, para que una conversación pueda alternar entre
proveedores sin perder el contexto anterior. Los proveedores Ollama y compatibles con OpenAI
transportan tool calls en streaming. Las llamadas y resultados de herramientas quedan en los
mensajes del chat y las solicitudes de autorización se relacionan con la ejecución que las inició;
no se mantiene una tabla separada de ejecuciones de comandos.

## Proveedores

`GET /models` consulta Ollama y los proveedores cloud habilitados del usuario autenticado. Cada
proveedor guarda la URL y la API key cifrada en la tabla `providers`; `.env` solo contiene la clave
maestra `PROVIDER_ENCRYPTION_KEY`, no las API keys. La respuesta identifica cada modelo con su
proveedor y tipo (`local` o `cloud`), incluye `context_length` y `num_ctx` cuando el proveedor puede
determinarlos y nunca incluye credenciales.

| Método y ruta | Cuerpo | Respuesta |
|---|---|---|
| `GET /providers` | — | 200 con la lista; incluye Ollama local como compartido |
| `POST /providers` | `{provider_type, api_key}` | 201 con OpenCode Zen o NVIDIA conectado |
| `PATCH /providers/{id}` | `{name?, base_url?, api_key?, enabled?}` | 200 con el proveedor actualizado |
| `DELETE /providers/{id}` | — | 204 |

Cada proveedor devuelve `id`, `name`, `provider_type`, `base_url`, `enabled`, `shared`,
`has_api_key`, `status` (`ready`, `incomplete` o `disabled`) y `warning`. La API key se guarda cifrada
y nunca se devuelve. `ready` indica configuración completa, no conectividad verificada.

| Código | Cuándo |
|---|---|
| 401 | Falta la sesión |
| 403 | Se intenta modificar o borrar Ollama local compartido |
| 404 | El proveedor no existe o pertenece a otro usuario |
| 409 | Ya existe un proveedor con ese nombre |
| 422 | Validación: `provider_type` inválido u `ollama`, URL sin `http(s)://`, nombre o API key vacíos |

`POST /providers` solo acepta `provider_type="opencode_zen"`, `"nvidia"` u `"ollama_cloud"`. El
backend asigna el nombre y la URL oficial de cada proveedor (`https://opencode.ai/zen/v1`,
`https://integrate.api.nvidia.com/v1` y `https://ollama.com/v1`), cifra la API key y no acepta URLs
personalizadas durante el alta. Ollama local es compartido y de solo lectura; `PATCH` no cambia el
tipo de proveedor.

Los proveedores cloud con configuración incompleta o credenciales ilegibles se omiten de `/models` y
del chat; el stream lo informa con el evento `aviso` sin cortarlo.

Las API keys se cifran con Fernet usando `PROVIDER_ENCRYPTION_KEY` de `.env`; se puede generar con el
comando indicado en `.env.example`. La clave debe mantenerse estable y protegida: sin ella no es
posible descifrar las credenciales ya guardadas. Los proveedores externos son de cada usuario y
Ollama local no requiere API key.

## Reglas

- Flujo único: `routes → controllers → services → (core/db | providers)`.
- Controllers no acceden a base de datos; todo pasa por services.
- Providers no contienen lógica de negocio ni acceden a base de datos.
- Configuración pública en `core/config/config.json`; secretos solo en `.env`.
- Permisos de herramientas y aislamiento del workspace se validan en el backend al ejecutar.
- Textos visibles al usuario final en español.

## Documentación

- [`docs/PRD.MD`](../docs/PRD.MD) — requisitos del producto.
- [`docs/architecture.md`](../docs/architecture.md) — arquitectura y capas.
- [`docs/Ai-Development-log.md`](../docs/Ai-Development-log.md) — registro de cambios de IA.
- `backend/docs/` — documentación exclusiva del backend.

## Estado

Backend operativo: autenticación, workspaces y rutas seguras, proveedores Ollama y cloud, chats con
historial y adjuntos, streaming SSE, herramientas de archivos con diffs, comandos y operaciones de
agentes con aprobación humana, orquestación Plan/Build, conexión MCP real y RAG con ChromaDB.
Cubierto con 193 tests (pytest), ruff y pyright en CI. Estado por issue en
[`docs/issues.md`](../docs/issues.md).
