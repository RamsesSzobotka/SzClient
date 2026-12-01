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
| Búsqueda vectorial | ChromaDB (opcional, RAG) |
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

Variables de entorno: copiar `.env.example` a `.env` y ajustar los valores. `.env` no se versiona.
La configuración pública está en `core/config/config.json`; los secretos se mantienen fuera de ese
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
  `GET /workspaces/{id}/changes` consulta el historial de acciones y diffs.

Las escrituras son atómicas y solo se confirman si también se registra su cambio. Las operaciones
rechazan rutas fuera de la raíz, symlinks y archivos excluidos por `indexing` en
`core/config/config.json`; solo se procesan archivos de texto UTF-8 de hasta 1 MB.

Las API keys de proveedores se guardan cifradas con Fernet. Antes de registrar proveedores,
configurar `PROVIDER_ENCRYPTION_KEY` en `.env`; se puede generar con el comando indicado en
`.env.example`. La clave debe mantenerse estable y protegida: sin ella no es posible descifrar las
credenciales ya guardadas. Los proveedores externos y las preferencias de cliente pertenecen a cada
usuario; Ollama local es compartido y no requiere API key.

La lista autenticada `GET /models` consulta Ollama y los proveedores cloud habilitados que pertenecen
al usuario autenticado. Cada proveedor guarda la URL y la API key cifrada en la tabla `providers`;
`.env` solo contiene la clave maestra `PROVIDER_ENCRYPTION_KEY`, no las API keys. La respuesta
identifica cada modelo con su proveedor y tipo (`local` o `cloud`), y nunca incluye credenciales.
El streaming de proveedores normaliza los fragmentos de texto y thinking por separado; el endpoint
de chat/SSE mantiene cada turno en el historial persistente.

La API autenticada `/chats` permite crear y listar conversaciones, actualizar su título y workspace,
eliminar conversaciones y consultar `GET /chats/{id}/messages`. Cada mensaje conserva rol,
contenido, thinking, estado y modelo. `POST /chats/{id}/messages/stream` guarda un turno nuevo;
`POST /chats/{id}/messages/{message_id}/regenerate` regenera la última respuesta sin volver a crear
el mensaje del usuario. El evento `uso` informa tokens y porcentaje solo cuando el proveedor entrega
contadores reales; si el proveedor no los ofrece, esos valores quedan como `null`.

Los modelos se guardan por mensaje, no por chat, para que una conversación pueda alternar entre
proveedores sin perder el contexto anterior. Las llamadas a herramientas quedan en los mensajes del
chat y las solicitudes de autorización se relacionan con el chat y el identificador de llamada; no
se mantiene una tabla separada de ejecuciones.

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

Entorno inicial listo: dependencias resueltas con `uv`, aplicación FastAPI arrancable desde
`Main.py` con `GET /health`. La configuración centralizada de backend está disponible en
`core/config/`.
