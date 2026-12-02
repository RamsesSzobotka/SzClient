# MCP en SzClient

SzClient guarda definiciones de servidores **MCP** (Model Context Protocol) en el formato OpenCode
(`mcp.servers.<nombre>`). La conexión y exposición de herramientas a los agentes queda pendiente
(SZ-24).

Archivo único de configuración: `backend/core/config/config.json`.

---

## 1. Dónde se configura

| Vía | Cómo | Quién escribe |
|---|---|---|
| **Manual** | Editar `backend/core/config/config.json` y guardar | El usuario |
| **Desde la aplicación** | Pestaña **MCP** del modal de configuración | La UI llama a la API y el backend escribe el JSON |

Ambas vías terminan en el mismo archivo. Al consultar la API, el backend compara el hash y la fecha
de modificación; vuelve a validar y cargar la definición solo si el contenido cambió. Editar el JSON
a mano y usar la UI son compatibles, no excluyentes. La reconexión de servidores pertenece a SZ-24.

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

### 2.1 Servidor local (transporte stdio)

El formato admite procesos locales por entrada y salida estándar. SzClient aún no los inicia; la
conexión corresponde a SZ-24.

| Campo | Obligatorio | Descripción |
|---|---|---|
| `type` | Sí | `"local"` |
| `command` | Sí | Ejecutable seguido de sus argumentos, en lista |
| `cwd` | No | Directorio del proceso. Las rutas relativas se resuelven desde la raíz del backend |
| `environment` | No | Variables del entorno del proceso |
| `disabled` | No | `true` deja el servidor configurado pero sin conexión. Por defecto `false` |
| `timeout` | No | Tiempos específicos del servidor |

### 2.2 Servidor remoto (transporte Streamable HTTP)

El formato admite endpoints remotos. SzClient aún no se conecta a ellos; la conexión corresponde a
SZ-24.

| Campo | Obligatorio | Descripción |
|---|---|---|
| `type` | Sí | `"remote"` |
| `url` | Sí | Endpoint HTTP absoluto |
| `headers` | No | Cabeceras HTTP enviadas al endpoint |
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
valores literales. La sustitución de referencias al conectar corresponde a SZ-24.

### 2.4 Accesos por agente

Los accesos ya no se declaran en `config.json`: viven en la tabla `agent_configs` (`allowed_tools`
y `allowed_mcp`) y se editan por API. `"*"` significa todas las herramientas. La lista `allowed_mcp`
referencia servidores por nombre; un servidor no listado no expone herramientas a ese agente, aunque
esté conectado. La UI los consulta con `GET /agent-permissions` y los cambia con
`PUT /agents/{id}/permissions`.

---

## 3. Lectura y recarga de definiciones

1. La API lee `config.json` y valida el documento y el esquema de cada servidor.
2. Se conserva una copia en memoria; las siguientes consultas comparan hash y fecha de modificación.
3. Si el contenido cambia externamente, se valida y recarga antes de responder.
4. Si el archivo contiene JSON inválido, la API informa el error y no lo sobrescribe.
5. Escribir desde la API valida la configuración y reemplaza el archivo de forma atómica.

El ciclo de conexión, sus estados y el catálogo de herramientas se implementan en SZ-24.

---

## 4. API

| Método | Ruta | Qué hace |
|---|---|---|
| `GET` | `/mcp/servers` | Lista definiciones |
| `POST` | `/mcp/servers` | Crea un servidor con `{name, server}` |
| `PUT` | `/mcp/servers/{nombre}` | Reemplaza la definición de un servidor |
| `DELETE` | `/mcp/servers/{nombre}` | Elimina la definición |

Reglas:

- Escribir un servidor valida el esquema antes de tocar el archivo. Un JSON inválido se rechaza con
  un error de validación y **no** se sobrescribe el archivo.
- La escritura es atómica: archivo temporal y reemplazo.
- Ningún endpoint devuelve el valor de un secreto: solo la definición con las referencias
  `{env:...}`.
- Todos los endpoints requieren una sesión autenticada.

---

## 5. Seguridad

- Un servidor MCP local puede ejecutar código en la máquina. Solo se debe habilitar bajo decisión
  explícita del usuario.
- La aplicación de permisos por agente y el aislamiento de las herramientas MCP se implementarán
  con la conexión en SZ-24.
- Los secretos no salen del backend: ni en la API, ni en los logs, ni en el AI Development Log.

---

## 6. Pendientes

- Conexión local/remota, prueba y estado de servidores (SZ-24).
- Exponer herramientas MCP a los agentes con sus permisos (SZ-24).
- Soporte de OAuth para servidores remotos.
- Límite de herramientas MCP expuestas por agente y registro de su uso.

El servidor MCP mínimo de prueba está en `backend/tests/fixtures/mcp_test_server.py`. Se puede
verificar su handshake, catálogo y respuesta con `uv run pytest tests/test_mcp_test_server.py`.
