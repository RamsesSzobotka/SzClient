# MCP en SzClient

SzClient consume servidores **MCP** (Model Context Protocol) de terceros. Guarda sus definiciones en
el formato OpenCode (`mcp.servers.<nombre>`), mantiene las conexiones, expone sus herramientas a los
agentes y muestra el estado de cada servidor en la API y en el panel de contexto.

Archivo único de configuración: `backend/core/config/config.json`.

---

## 1. Dónde se configura

| Vía | Cómo | Quién escribe |
|---|---|---|
| **Manual** | Editar `backend/core/config/config.json` y guardar | El usuario |
| **Desde la aplicación** | Pestaña **MCP** del modal de configuración | La UI llama a la API y el backend escribe el JSON |

Ambas vías terminan en el mismo archivo. Al consultar la API, el backend compara el hash y la fecha
de modificación; vuelve a validar y cargar la definición solo si el contenido cambió. Editar el JSON
a mano y usar la UI son compatibles, no excluyentes. Después de leer o escribir la configuración, el
backend reconcilia las conexiones: cierra las que desaparecieron o cambiaron y abre las nuevas.

Toda escritura del JSON pasa por la API: el archivo solo lo modifica el backend.

---

## 2. Formato

```jsonc
{
  "mcp": {
    "timeout": {
      "startup": 30000,
      "catalog": 30000,
      "execution": 600000
    },
    "servers": {
      "filesystem": {
        "type": "local",
        "command": ["npx", "-y", "@modelcontextprotocol/server-filesystem", "C:/docs"],
        "cwd": ".",
        "environment": {
          "LOG_LEVEL": "info",
          "MCP_API_KEY": "{env:MCP_API_KEY}"
        },
        "disabled": false
      },
      "context7": {
        "type": "remote",
        "url": "https://mcp.context7.com/mcp",
        "headers": {
          "CONTEXT7_API_KEY": "{env:CONTEXT7_API_KEY}"
        },
        "disabled": false
      }
    }
  }
}
```

Los tiempos globales son opcionales; cada servidor puede sobrescribirlos con su propio `timeout`.
`startup` limita la conexión y el handshake, `catalog` el listado de herramientas y los `ping`, y
`execution` cada llamada a herramienta.

### 2.1 Servidor local (transporte stdio)

SzClient inicia el proceso y habla MCP por entrada y salida estándar.

| Campo | Obligatorio | Descripción |
|---|---|---|
| `type` | Sí | `"local"` |
| `command` | Sí | Ejecutable seguido de sus argumentos, en lista |
| `cwd` | No | Directorio del proceso. Las rutas relativas se resuelven desde la raíz del backend |
| `environment` | No | Variables del entorno del proceso; admite referencias `{env:NOMBRE}` |
| `disabled` | No | `true` deja el servidor configurado pero sin conexión. Por defecto `false` |
| `timeout` | No | Tiempos específicos del servidor |

### 2.2 Servidor remoto (transporte Streamable HTTP)

SzClient se conecta al endpoint con el cliente HTTP del SDK y cabeceras opcionales.

| Campo | Obligatorio | Descripción |
|---|---|---|
| `type` | Sí | `"remote"` |
| `url` | Sí | Endpoint HTTP absoluto |
| `headers` | No | Cabeceras HTTP enviadas al endpoint; admiten referencias `{env:NOMBRE}` |
| `disabled` | No | `true` deja el servidor configurado pero sin conectar |
| `timeout` | No | Tiempos específicos del servidor |

OAuth queda fuera del alcance actual: por ahora se autentica con cabeceras y variables de entorno.

### 2.3 Secretos

Nunca se escribe un secreto en el JSON. Se referencia una variable del entorno del backend:

```jsonc
"headers": { "Authorization": "Bearer {env:MCP_API_KEY}" }
```

Los valores reales viven en `backend/.env`. La API guarda y devuelve únicamente la referencia
`{env:NOMBRE}`; los campos sensibles (por ejemplo, token, contraseña o autorización) rechazan
valores literales. Al conectar, el backend sustituye cada referencia inline por el valor de la
variable; una variable ausente se resuelve como cadena vacía.

### 2.4 Accesos por agente

Los accesos viven en la tabla `agent_configs` (`allowed_tools` y `allowed_mcp`) y se editan por API.
`allowed_mcp` referencia servidores por nombre; un servidor no listado no expone herramientas a ese
agente, aunque esté conectado. `"*"` significa todos los servidores y solo es válido para un agente
principal. El agente Plan es de solo lectura y no recibe herramientas MCP. La UI consulta los
accesos con `GET /agent-permissions` y los cambia con `PUT /agents/{id}/permissions`.

---

## 3. Conexiones, estados y catálogo

`services/McpClientService.py` mantiene un gestor único por proceso, iniciado y detenido con la
aplicación. Cada servidor habilitado corre en su propia tarea: abre y cierra el transporte y la
sesión MCP en esa misma tarea, y atiende las peticiones de la aplicación por una cola.

1. `reconcile()` compara la configuración vigente con las conexiones abiertas mediante una huella de
   la definición y los tiempos.
2. Los servidores eliminados, deshabilitados o modificados se desconectan; los nuevos se conectan en
   paralelo.
3. Cada conexión hace `initialize()` y recorre `tools/list` completo (incluidos cursores) para armar
   su catálogo.
4. Un servidor con error se reintenta automáticamente cada ~30 s. Los servidores conectados reciben
   un `ping` de salud cada ~30 s; si una llamada o el `ping` falla, el servidor pasa a `error` y sus
   herramientas dejan de estar disponibles.
5. Si el archivo contiene JSON inválido, la API informa el error y no lo sobrescribe; las conexiones
   existentes se conservan.

Estados posibles: `connected`, `connecting`, `disabled` y `error`.

### 3.1 Herramientas expuestas

Cada herramienta se expone como `<servidor>_<herramienta>`, por ejemplo `context7_query-docs`. El
nombre se sanea a `[A-Za-z0-9_-]`; si supera 64 caracteres se trunca y se le agrega un sufijo hash
estable. Si el nombre resultante choca con una herramienta interna de SzClient, la herramienta MCP
se omite con un aviso en el log.

Las herramientas MCP se suman al catálogo del agente en cada ejecución, filtradas por su
`allowed_mcp`. Sus llamadas no piden aprobación del usuario: los permisos del agente son el control
de acceso. El agente principal y los subagentes usan cada uno su propia lista.

---

## 4. API

| Método | Ruta | Qué hace |
|---|---|---|
| `GET` | `/mcp/servers` | Lista definiciones con `status`, `error` y `tools` |
| `POST` | `/mcp/servers` | Crea un servidor con `{name, server}` y devuelve su estado |
| `PUT` | `/mcp/servers/{nombre}` | Reemplaza la definición, reconecta y devuelve el estado |
| `DELETE` | `/mcp/servers/{nombre}` | Elimina la definición y desconecta el servidor |

Cada elemento de la respuesta tiene esta forma:

```json
{
  "name": "context7",
  "server": { "type": "remote", "url": "https://mcp.context7.com/mcp" },
  "status": "connected",
  "error": null,
  "tools": [{ "name": "context7_resolve-library-id", "description": "…" }]
}
```

Reglas:

- Escribir un servidor valida el esquema antes de tocar el archivo. Un JSON inválido se rechaza con
  un error de validación y **no** se sobrescribe el archivo.
- La escritura es atómica: archivo temporal y reemplazo.
- Leer o escribir reconcilia las conexiones antes de responder, con el estado actualizado.
- Ningún endpoint devuelve el valor de un secreto: solo la definición con las referencias
  `{env:...}`.
- Todos los endpoints requieren una sesión autenticada.

---

## 5. Seguridad

- Un servidor MCP local puede ejecutar código en la máquina. Solo se debe habilitar bajo decisión
  explícita del usuario.
- Las herramientas MCP respetan `allowed_mcp` del agente que ejecuta la llamada; los subagentes no
  heredan los permisos del agente principal.
- El agente Plan no recibe herramientas MCP.
- Los secretos no salen del backend: ni en la API, ni en los logs, ni en el AI Development Log.
- Las llamadas MCP no piden aprobación interactiva. Si se necesita ese control en el futuro, debe
  agregarse explícitamente por servidor o herramienta.

---

## 6. Pendientes

- Soporte de OAuth para servidores remotos.
- Límite de herramientas MCP expuestas por agente y registro de su uso.
- Aprobación interactiva opcional para herramientas MCP sensibles.

## 7. Pruebas

- `backend/tests/test_mcp_test_server.py`: handshake y catálogo del fixture stdio mínimo.
- `backend/tests/test_mcp_client.py`: conexión local, permisos, servidor deshabilitado, eliminación,
  caída del proceso y servidor remoto Streamable HTTP levantado en el mismo test.
- `backend/tests/test_mcp_api.py`: CRUD, estado en la API y permisos `allowed_mcp`.

El servidor MCP mínimo de prueba está en `backend/tests/fixtures/mcp_test_server.py`. Se puede
verificar su handshake, catálogo y respuesta con `uv run pytest tests/test_mcp_test_server.py`.
