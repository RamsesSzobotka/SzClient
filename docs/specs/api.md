# Spec: API

Contrato HTTP del backend (FastAPI). Base: `VITE_API_URL` del frontend (`http://127.0.0.1:8000` por
defecto). Autenticación por cookie de sesión `HttpOnly`; los errores usan códigos HTTP estándar y un
mensaje en español. 66 endpoints agrupados por recurso.

## Autenticación (`/auth`)

| Método y ruta | Función |
|---|---|
| `POST /auth/register` | Crea la cuenta e inicia sesión. |
| `POST /auth/login` | Inicia sesión y emite la cookie. |
| `POST /auth/logout` | Revoca la sesión y borra la cookie. |
| `GET /auth/me` | Devuelve el usuario autenticado. |

## Chats (`/chats`)

| Método y ruta | Función |
|---|---|
| `POST /chats` · `GET /chats` | Crear y listar conversaciones (excluye borradas). |
| `PATCH /chats/{id}` · `DELETE /chats/{id}` | Renombrar, asociar workspace y borrado lógico. |
| `GET /chats/{id}/messages` | Historial ordenado del chat. |
| `POST /chats/{id}/messages/stream` | Turno nuevo con SSE; acepta `agent_id` y `attachment_ids`. |
| `POST /chats/{id}/messages/{message_id}/regenerate` | Regenera la última respuesta. |
| `GET /chats/{id}/agent-runs` · `GET /chats/{id}/agent-runs/{run_id}` | Ejecuciones y delegaciones. |

Contrato SSE: eventos `agent_run`, `thinking`, `token`, `tool`, `aprobacion`, `uso`, `aviso`, `fin`,
`error` y `titulo` (ver [architecture.md](../architecture.md#streaming-sse)).

## Agentes

| Método y ruta | Función |
|---|---|
| `GET /agents` · `POST /agents` | Listar y crear agentes. |
| `GET /agents/{id}` · `PATCH /agents/{id}` · `DELETE /agents/{id}` | Consultar, editar y eliminar. |
| `POST /agents/proposals` | Configuración propuesta desde lenguaje natural; no guarda. |
| `GET /agent-permissions` · `PUT /agents/{id}/permissions` | Ver y cambiar herramientas y `use_mcp`. |
| `POST /chats/{chat_id}/agents` | Crear subagente desde el chat (requiere aprobación). |
| `PATCH`/`DELETE /chats/{chat_id}/agents/{id}` | Editar o eliminar subagente (requiere aprobación). |
| `POST /agent-authorizations/{id}/decision` | Resolver la aprobación de una operación de agente. |

## Comandos y autorizaciones

| Método y ruta | Función |
|---|---|
| `POST /chats/{chat_id}/commands` | Solicita `run_command`; sin aprobación no ejecuta. |
| `POST /authorizations/{id}/decision` | Aprueba o deniega el comando exacto. |

## Workspaces (`/workspaces`)

| Método y ruta | Función |
|---|---|
| `GET /workspaces` · `POST /workspaces` | Listar y registrar una carpeta. |
| `GET /workspaces/browse` | Navegar el sistema de archivos para elegir carpeta. |
| `GET /workspaces/active` · `PUT /workspaces/active` | Workspace activo global (único). |
| `POST /workspaces/{id}/open` · `POST /workspaces/{id}/reconnect` · `POST /workspaces/{id}/reveal` | Abrir, reconectar carpeta movida y abrir en el explorador. |
| `DELETE /workspaces/{id}` | Elimina el registro, no los archivos. |
| `GET /workspaces/{id}/tree` · `GET /workspaces/{id}/files` | Árbol y contenido de una carpeta. |
| `GET`/`PUT`/`PATCH`/`DELETE /workspaces/{id}/file` | Leer, escribir, reemplazar texto y borrar archivo. |
| `POST /workspaces/{id}/directories` | Crear carpeta. |
| `GET /workspaces/{id}/search` | Buscar por contenido, nombre o ambos. |
| `POST /workspaces/{id}/index` · `GET /workspaces/{id}/semantic-search` | Indexación incremental y búsqueda vectorial. |
| `GET /workspaces/{id}/changes` | Historial de cambios con diff. |
| `POST /workspaces/{id}/changes/revert` · `POST /workspaces/{id}/changes/keep` | Deshacer o mantener cambios. |

## Modelos y proveedores

| Método y ruta | Función |
|---|---|
| `GET /models` | Modelos locales y cloud del usuario, con `num_ctx` cuando se conoce. |
| `GET /providers` · `POST /providers` | Listar y conectar OpenCode Zen o NVIDIA. |
| `PATCH /providers/{id}` · `DELETE /providers/{id}` | Editar y desconectar. Ollama compartido responde 403. |

## MCP (`/mcp/servers`)

| Método y ruta | Función |
|---|---|
| `GET /mcp/servers` · `POST /mcp/servers` | Listar con estado y crear definición. |
| `POST /mcp/servers/test` | Probar conexión sin guardar. |
| `PUT /mcp/servers/{name}` · `DELETE /mcp/servers/{name}` | Editar y eliminar. |

## Adjuntos (`/attachments`)

| Método y ruta | Función |
|---|---|
| `POST /attachments` | Subir archivo (multipart); deduplica por SHA-256. |
| `GET /attachments` · `DELETE /attachments` | Listar y borrar todos los del usuario. |
| `GET /attachments/{id}` · `DELETE /attachments/{id}` | Descargar y borrar uno; `?force=true` si ya se envió. |
| `POST /attachments/{id}/reuse` | Dejarlo pendiente para otro chat. |

## Salud

`GET /health` responde `200` con `{"status": "ok"}`.

## Referencias

- Reglas que la API hace cumplir: [business-rules.md](business-rules.md).
- Detalle de agentes: [backend/docs/agents.md](../../backend/docs/agents.md).
- Detalle de MCP: [backend/docs/mcp.md](../../backend/docs/mcp.md).
