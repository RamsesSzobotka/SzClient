# Agentes

Los agentes son recursos compartidos por el equipo. Se guardan en las tablas `agents` y
`agent_configs` y su system prompt vive en Markdown bajo `core/config/agents/`.

## Archivos

| Ruta | Contenido |
|---|---|
| `core/config/agents/subAgents/<slug>-<id>.md` | System prompt de cada subagente creado desde la API |
| `core/config/agents/mainAgents/` | Prompts de los agentes principales |
| `core/config/agents/agentProposal.md` | Prompt de sistema que usa el modelo para proponer una configuración |

Los prompts se escriben en inglés y no listan herramientas: describen rol, método y límites. Las
herramientas disponibles se inyectan desde la configuración del agente al construir el request.

El directorio base se configura con `AGENTS_PROMPTS_DIR` (por defecto `core/config/agents`).
`prompt_path` guarda la ruta relativa a ese directorio; la escritura es atómica y el archivo se
borra al eliminar el agente.

## Ejecución y delegación

La migración `6f3a2c9d1e74` registra los agentes principales Plan y Build si esos nombres no existen.
La migración `8a7b6c5d4e3f` registra el agente principal Orchestrator.
La migración `9b8c7d6e5f4a` registra el agente principal Light.
Plan queda limitado en el backend a lectura, búsqueda y delegación, incluso si su configuración
incluyera herramientas de escritura; Build usa las herramientas de su configuración (sin delegación);
Orchestrator usa sus herramientas configuradas con delegación como modo principal. Light es un
builder con prompt reducido, sin MCP (`use_mcp` en false) ni herramientas de delegación, pero con
herramientas de workspace y de administración de subagentes. Para iniciar
una ejecución, `POST /chats/{chat_id}/messages/stream` acepta `agent_id` además de `content`, `model`
y las opciones del proveedor. Sin `agent_id`, el chat conserva el flujo de texto existente.

Las ejecuciones se guardan en `agent_runs` y se consultan con `GET /chats/{chat_id}/agent-runs` o
`GET /chats/{chat_id}/agent-runs/{run_id}`. Ambas rutas verifican que el usuario sea dueño del chat.
Cada fila conserva el agente y nombre, chat, tarea, resultado/error, estado, fechas y `parent_run_id`;
`duration_ms` se deriva de `started_at` y `finished_at`. Los estados terminales son `completed`,
`error` e `interrupted`. Las ejecuciones de subagentes guardan además su `thinking` acumulado, que
se persiste con el mismo throttling que la respuesta principal.

Los agentes principales pueden delegar con `delegate_task` a un agente `specialized` habilitado. El
subagente recibe solo su tarea y contexto explícito, guarda su propio resultado y apunta a la
ejecución principal; no recibe herramientas de administración ni de delegación. El límite es de tres
delegaciones por ejecución principal.

- **Plan**: consulta `list_agents` y delega si un subagente encaja; si no, lo hace él mismo (solo lectura).
- **Build**: **no delega**; ejecuta todo directamente. Puede crear y gestionar subagentes, pero no les asigna tareas.
- **Orchestrator**: **modo delegación primero**. Antes de cada tarea, consulta `list_agents`; si un subagente encaja, le delega con `delegate_task` y presenta su resultado; solo ejecuta directamente cuando ningún subagente habilitado encaja.
- **Light**: **builder directo** con prompt reducido. No usa MCP ni delega tareas; ejecuta los cambios directamente y puede proponer y gestionar subagentes con aprobación del usuario. La herramienta `run_command` emite
`aprobacion` y espera la decisión del dueño del chat; el comando no se ejecuta mientras permanezca
pendiente. `run_command` acepta `background=true` (misma aprobación obligatoria): lanza el comando
sin esperar, devuelve `status: "background"` con `process_id` y `pid`, y captura la salida en un
archivo temporal. `command_status` consulta estado, código de salida y salida truncada de un
proceso del chat; `stop_command` lo detiene junto con su árbol de procesos. Los procesos se
registran en memoria en `services/CommandProcessService.py`, aislados por `chat_id`, y se limpian al
eliminar el chat o detener el backend. Los mensajes
`tool` y las solicitudes de autorización guardan el `agent_run_id`; los mensajes `tool` incluyen
además el nombre de la herramienta, su estado, los argumentos recibidos y el resultado en `content`.

El stream emite `agent_run` al iniciar cada ejecución, `tool` al resolver una llamada de herramienta,
`aprobacion` al solicitar autorización, y mantiene `token`, `thinking`, `uso`, `fin` y `error` para
la respuesta principal. El evento `aprobacion` de administración de agentes incluye `kind: "agent"` y
`agent` con la configuración propuesta (un objeto al crear o editar, `null` al eliminar). La tarjeta
visual de aprobación y el selector de agente pertenecen a los issues de frontend.

Las herramientas de servidores MCP se suman al catálogo en cada ejecución y se nombran
`<servidor>_<herramienta>`. Cada agente las recibe todas solo si `use_mcp` es true; si es false, no
recibe ninguna. Es un booleano, no una lista de servidores. El agente Plan no recibe ninguna. Sus
llamadas no piden aprobación: los permisos del agente son el control de acceso. La conexión y el
estado de los servidores se documentan en `backend/docs/mcp.md`.

## Catálogo de herramientas

`services/ToolCatalog.py` es la única definición de cada herramienta: nombre, descripción en
inglés, esquema JSON de parámetros, si requiere aprobación y si es de administración de agentes.
`AgentService` deriva de ahí los nombres válidos, así que agregar una herramienta es código, no una
migración ni un seed.

Herramientas del workspace: `list_files`, `read_file`, `write_file`, `edit_file`, `delete_file`,
`create_directory`, `search_files`, `search_in_files`, `run_command`, `command_status`,
`stop_command`.

Herramientas generales y de ejecución: `list_agents`, `get_agent`, `delegate_task`,
`list_executions`, `get_execution_result`.

Herramientas de administración: `propose_agent`, `create_agent`, `update_agent`, `delete_agent`.

Reglas:

1. Un nombre fuera del catálogo devuelve `422`.
2. Un subagente (`agent_type = "specialized"`) no puede incluir herramientas de administración o
   `delegate_task`, ni el comodín `*`. Así no puede editar sus permisos ni delegar recursivamente.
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
| `GET /agent-permissions` | — | Agentes con `allowed_tools`/`use_mcp` y catálogo de herramientas |
| `PUT /agents/{id}/permissions` | `{"allowed_tools": [...], "use_mcp": true}` | Reemplaza las herramientas y el uso de MCP y devuelve el cambio |
| `DELETE /agents/{id}` | — | Elimina el agente y su prompt |
| `POST /agents/proposals` | `{"description", "model"}` | Pide al modelo una configuración editable; no guarda nada |
| `POST /chats/{chat_id}/agents` | `{"acting_agent_id", "agent": AgentCreate}` | Solicita crear un subagente |
| `PATCH /chats/{chat_id}/agents/{id}` | `{"acting_agent_id", "agent": AgentUpdate}` | Solicita editar un subagente |
| `DELETE /chats/{chat_id}/agents/{id}?acting_agent_id=` | — | Solicita eliminar un subagente |
| `POST /agent-authorizations/{id}/decision` | `{"approved", "reason", "agent"}` | Aprueba o deniega la solicitud; `agent` opcional reemplaza la configuración propuesta |

`AgentCreate` contiene `name`, `description`, `specialty`, `system_prompt`, `allowed_tools`,
`use_mcp`, `agent_type` y `enabled`. `AgentUpdate` acepta los mismos campos de forma opcional.

La propuesta fuerza `agent_type = "specialized"` y valida las herramientas devueltas por el modelo.
Si el modelo no devuelve JSON válido o propone herramientas de administración, responde `422`.

Los agentes principales entrevistan al usuario antes de crear un subagente: preguntan qué debe poder
hacer, recomiendan los permisos mínimos que cumplen la tarea y muestran el borrador con
`propose_agent`; `create_agent` solo se usa después de que el usuario confirma esa configuración. La
propuesta escribe nombre, descripción y especialidad en el idioma del usuario, con acciones en
lenguaje natural ("leer archivos", "ejecutar comandos") y sin identificadores internos de
herramientas; solo el `system_prompt` se guarda en inglés.

## Permisos

`GET /agent-permissions` es la vista para la interfaz: devuelve cada agente con `allowed_tools` y
`use_mcp`, y el catálogo con `description`, `requires_approval` y `available_to_subagents`. `*`
significa todas las herramientas y solo es válido para un agente principal. `use_mcp` true da acceso
a las herramientas de todos los servidores MCP configurados; false, a ninguna.

`PUT /agents/{id}/permissions` recibe la lista completa de herramientas y, opcionalmente, `use_mcp`.
Valida las herramientas contra el catálogo y responde con el resultado y la diferencia:

```json
{
  "agent_id": "…",
  "name": "Plan",
  "agent_type": "main",
  "allowed_tools": ["read_file"],
  "use_mcp": true,
  "added": [],
  "removed": ["list_files"]
}
```

La diferencia se calcula sobre la lista literal: quitar `*` aparece como `removed: ["*"]`. Si se
omite `use_mcp`, el valor no cambia.

## Flujo de aprobación

Igual que `run_command`:

1. La primera llamada crea una fila en `agent_authorization_requests` y devuelve
   `{"status": "pending_approval", "authorization_id": ...}`. No se guarda ningún cambio.
2. Repetir la misma llamada devuelve la solicitud pendiente existente.
3. Solo el dueño del chat resuelve la solicitud con `POST /agent-authorizations/{id}/decision`.
4. Una aprobación vale para esa acción y esa configuración exactas. La siguiente llamada idéntica
   ejecuta el cambio, lo marca con `consumed_at` y registra un mensaje `tool` en el chat.
5. Una denegación devuelve `denied` con `denial_reason` y no modifica agentes.

Al aprobar se puede enviar `agent` con la configuración editada. Se valida igual que la propuesta
original, reemplaza el `payload` de la solicitud y conserva su hash, así que la siguiente llamada
idéntica ejecuta la versión aprobada. Si la configuración no es válida responde `422` y la solicitud
sigue pendiente. Al eliminar, `agent` se ignora.

La operación exacta se identifica con un hash de la acción, el agente objetivo y la configuración
propuesta, por lo que editar cualquier campo genera una solicitud nueva.
