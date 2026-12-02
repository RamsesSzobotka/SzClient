# Agentes

Los agentes son recursos compartidos por el equipo. Se guardan en las tablas `agents` y
`agent_configs` y su system prompt vive en Markdown bajo `core/config/agents/`.

## Archivos

| Ruta | Contenido |
|---|---|
| `core/config/agents/subAgents/<slug>-<id>.md` | System prompt de cada subagente creado desde la API |
| `core/config/agents/mainAgents/` | Prompts de los agentes principales |
| `core/config/agents/agentProposal.md` | Prompt de sistema que usa el modelo para proponer una configuración |

El directorio base se configura con `AGENTS_PROMPTS_DIR` (por defecto `core/config/agents`).
`prompt_path` guarda la ruta relativa a ese directorio; la escritura es atómica y el archivo se
borra al eliminar el agente.

## Herramientas permitidas

`allowed_tools` se valida contra el catálogo registrado:

`list_files`, `read_file`, `write_file`, `edit_file`, `delete_file`, `create_directory`,
`search_files`, `search_in_files`, `run_command`.

Reglas:

1. Un nombre fuera del catálogo devuelve `422`.
2. Un subagente (`agent_type = "specialized"`) no puede incluir `propose_agent`, `create_agent`,
   `update_agent` ni `delete_agent`, ni el comodín `*`. Así no puede editar sus propios permisos.
3. Solo un agente principal (`agent_type = "main"`) habilitado puede administrar subagentes desde el
   chat.

## API

Todas las rutas requieren sesión.

| Método y ruta | Cuerpo | Efecto |
|---|---|---|
| `GET /agents` | — | Lista de agentes sin el system prompt |
| `GET /agents/{id}` | — | Agente con `system_prompt` leído del archivo |
| `POST /agents` | `AgentCreate` | Crea el agente, su configuración y el archivo del prompt |
| `PATCH /agents/{id}` | `AgentUpdate` | Actualiza solo los campos enviados |
| `DELETE /agents/{id}` | — | Elimina el agente y su prompt |
| `POST /agents/proposals` | `{"description", "model"}` | Pide al modelo una configuración editable; no guarda nada |
| `POST /chats/{chat_id}/agents` | `{"acting_agent_id", "agent": AgentCreate}` | Solicita crear un subagente |
| `PATCH /chats/{chat_id}/agents/{id}` | `{"acting_agent_id", "agent": AgentUpdate}` | Solicita editar un subagente |
| `DELETE /chats/{chat_id}/agents/{id}?acting_agent_id=` | — | Solicita eliminar un subagente |
| `POST /agent-authorizations/{id}/decision` | `{"approved", "reason"}` | Aprueba o deniega la solicitud |

`AgentCreate` contiene `name`, `description`, `specialty`, `system_prompt`, `allowed_tools`,
`allowed_mcp`, `agent_type` y `enabled`. `AgentUpdate` acepta los mismos campos de forma opcional.

La propuesta fuerza `agent_type = "specialized"` y valida las herramientas devueltas por el modelo.
Si el modelo no devuelve JSON válido o propone herramientas de administración, responde `422`.

## Flujo de aprobación

Igual que `run_command`:

1. La primera llamada crea una fila en `agent_authorization_requests` y devuelve
   `{"status": "pending_approval", "authorization_id": ...}`. No se guarda ningún cambio.
2. Repetir la misma llamada devuelve la solicitud pendiente existente.
3. Solo el dueño del chat resuelve la solicitud con `POST /agent-authorizations/{id}/decision`.
4. Una aprobación vale para esa acción y esa configuración exactas. La siguiente llamada idéntica
   ejecuta el cambio, lo marca con `consumed_at` y registra un mensaje `tool` en el chat.
5. Una denegación devuelve `denied` con `denial_reason` y no modifica agentes.

La operación exacta se identifica con un hash de la acción, el agente objetivo y la configuración
propuesta, por lo que editar cualquier campo genera una solicitud nueva.
