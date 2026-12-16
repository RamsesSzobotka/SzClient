# Spec: Reglas de negocio

Reglas vigentes del MVP y dónde se aplican. El backend es la autoridad: la interfaz solo las refleja.

## Acceso y propiedad

| Regla | Aplicación |
|---|---|
| Todo endpoint salvo `POST /auth/register`, `POST /auth/login` y `GET /health` exige sesión. | Cookie `HttpOnly` revocable; `user_sessions` guarda solo el hash del token. |
| Chats, mensajes, adjuntos y proveedores cloud pertenecen a un usuario. | Filtro por `user_id` en cada consulta. |
| Workspaces y agentes son compartidos por el equipo. | Sin `user_id`; el registro no se duplica por usuario. |
| Ollama local es el único proveedor compartido y de solo lectura. | `providers` con propietario nulo; `PATCH`/`DELETE` responden 403. |
| Un chat solo puede eliminarse o modificarse por su dueño. | Borrado lógico con `deleted_at`. |

## Workspaces y archivos

| Regla | Aplicación |
|---|---|
| Toda ruta es relativa a la raíz del workspace. | Se rechazan `..`, rutas absolutas y symlinks que resuelvan fuera de la raíz. |
| Eliminar un workspace no borra los archivos del proyecto. | Se elimina solo el registro. |
| Las escrituras son atómicas y quedan registradas con su diff. | `workspace_changes` con `before_content` y `kept`. |
| Los archivos excluidos por `indexing` no se leen ni se indexan. | `core/config/config.json`, cacheado por `mtime`. |
| `run_command` se ejecuta con el shell del sistema, no en un sandbox. | `cwd` limitado a la raíz; el control de riesgo es la aprobación humana. |

## Agentes y permisos

| Regla | Aplicación |
|---|---|
| Las herramientas de cada agente salen de `allowed_tools` validado contra el catálogo. | `agent_configs`; el prompt nunca lista herramientas. |
| `use_mcp` es booleano: `true` usa todos los servidores conectados, `false` ninguno. | `agent_configs.use_mcp`. |
| Plan queda limitado en el backend a lectura y búsqueda. | Restricción de `AgentService`, aunque su configuración pida más. |
| Un subagente no puede administrar agentes ni delegar. | `SUBAGENT_FORBIDDEN_TOOLS` (`create_agent`, `delegate_task`, comodín `*`, etc.). |
| Cada ejecución principal admite hasta tres delegaciones; sin recursión. | Loop de orquestación; `agent_runs.parent_run_id`. |
| El borrado de archivos y los comandos exigen autorización; escribir, crear y mover no. | Herramientas de workspace. |

## Aprobaciones

| Regla | Aplicación |
|---|---|
| Sin aprobación, el comando o la operación de agente no se ejecuta. | `authorization_requests`, `agent_authorization_requests`. |
| La aprobación vale para la acción exacta y se consume en un solo uso. | `consumed_at`; repetirla o cambiarla genera una solicitud nueva. |
| Solo el dueño del chat puede resolver la solicitud. | `POST /authorizations/{id}/decision`, `POST /agent-authorizations/{id}/decision`. |
| Una solicitud no decidida caduca a los 300 s y queda denegada. | `CommandService`. |
| Una denegación devuelve el motivo al agente. | `denial_reason`; mensaje `tool` en el chat. |

## Modelos, configuración y secretos

| Regla | Aplicación |
|---|---|
| El proveedor y el modelo se guardan por mensaje, no por chat. | `messages`; permite cambiar de modelo sin perder contexto. |
| Las API keys cloud se cifran y nunca se devuelven. | Fernet con `PROVIDER_ENCRYPTION_KEY`; `api_key_encrypted`. |
| Los secretos viven solo en `.env` o en `config.json` local, fuera de git. | `.env` no versionado; `config.json` se genera con el esqueleto por defecto. |
| Las variables `VITE_*` no contienen secretos. | Terminan en el bundle del navegador. |
| El frontend solo habla con la API HTTP del backend. | Sin SDKs de proveedores, sin claves, sin base de datos. |
| Todo texto visible al usuario final está en español. | Interfaz, errores y mensajes del backend. |

## Referencias

- Implementación y tablas: [architecture.md](../architecture.md).
- Contrato HTTP: [api.md](api.md).
