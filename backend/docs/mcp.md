# MCP en SzClient

SzClient se conecta a servidores **MCP** (Model Context Protocol) para exponer sus herramientas a los
agentes. El formato sigue el de OpenCode (`mcp.servers.<nombre>`), de modo que una configuración
escrita a mano sea recognizable.

Archivo único de configuración: `backend/core/config/config.json`.

---

## 1. Dónde se configura

| Vía | Cómo | Quién escribe |
|---|---|---|
| **Manual** | Editar `backend/core/config/config.json` y guardar | El usuario |
| **Desde la aplicación** | Pestaña **MCP** del modal de configuración | La UI llama a la API y el backend escribe el JSON |

Ambas vías terminan en el mismo archivo. El backend detecta cambios externos (hash y fecha de
modificación) y recarga la configuración, reconectando los servidores afectados. Editar el JSON a
mano y usar la UI son compatibles, no excluyentes.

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

El backend arranca el proceso y habla MCP por entrada y salida estándar.

| Campo | Obligatorio | Descripción |
|---|---|---|
| `type` | Sí | `"local"` |
| `command` | Sí | Ejecutable seguido de sus argumentos, en lista |
| `cwd` | No | Directorio del proceso. Las rutas relativas se resuelven desde la raíz del backend |
| `environment` | No | Variables del entorno del proceso |
| `disabled` | No | `true` deja el servidor configurado pero sin conectar. Por defecto `false` |
| `timeout` | No | Tiempos específicos del servidor |

### 2.2 Servidor remoto (transporte Streamable HTTP)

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

Los valores reales viven en `backend/.env`. La sustitución `{env:NOMBRE}` se resuelve al conectar;
un valor sin resolver es un error de configuración visible en el estado del servidor.

### 2.4 Accesos por agente

Los accesos ya no se declaran en `config.json`: viven en la tabla `agent_configs` (`allowed_tools`
y `allowed_mcp`) y se editan por API. `"*"` significa todas las herramientas. La lista `allowed_mcp`
referencia servidores por nombre; un servidor no listado no expone herramientas a ese agente, aunque
esté conectado. La UI los consulta con `GET /agent-permissions` y los cambia con
`PUT /agents/{id}/permissions`.

---

## 3. Ciclo de vida de una conexión

1. El backend carga `config.json` y valida el esquema de cada servidor.
2. Los servidores con `disabled: true` quedan como **deshabilitados** sin intentar conectar.
3. El resto se conecta: `local` arranca el proceso, `remote` abre la sesión HTTP.
4. Tras inicializar, se lista el catálogo de herramientas (`tools/list`) y de recursos.
5. Las herramientas se registran en el catálogo del agente con el nombre `<servidor>_<herramienta>`,
   sustituyendo cualquier carácter que no sea alfanumérico, `_` o `-` por `_`.
6. Si el servidor se desconecta, sus herramientas se retiran del catálogo y el estado pasa a
   `error` con el motivo.

Estados por servidor: `connected`, `connecting`, `disabled`, `error`.

---

## 4. API

| Método | Ruta | Qué hace |
|---|---|---|
| `GET` | `/api/mcp/servers` | Lista definiciones, estado de conexión y número de herramientas |
| `POST` | `/api/mcp/servers` | Crea o actualiza un servidor y lo guarda en `config.json` |
| `DELETE` | `/api/mcp/servers/{nombre}` | Elimina el servidor del archivo y desconecta |
| `POST` | `/api/mcp/servers/{nombre}/connect` | Conecta y devuelve el catálogo de herramientas |
| `POST` | `/api/mcp/servers/{nombre}/disconnect` | Desconecta sin borrar la definición |
| `GET` | `/api/mcp/servers/{nombre}/tools` | Herramientas expuestas por ese servidor |

Reglas:

- Escribir un servidor valida el esquema antes de tocar el archivo. Un JSON inválido se rechaza con
  el detalle del error y **no** se sobrescribe el archivo.
- La escritura es atómica: archivo temporal y reemplazo.
- Ningún endpoint devuelve el valor de un secreto: solo la definición con las referencias
  `{env:...}`.

---

## 5. Seguridad

- Un servidor MCP puede ejecutar código en la máquina (caso `local`). Solo se habilita bajo
  decisión explícita del usuario, y el estado de la conexión es visible en el panel de contexto.
- Las herramientas de MCP quedan sometidas al mismo perfil de permisos que las herramientas
  propias: Plan no puede escribir; Build sí, con aprobación en los comandos.
- Las rutas que exponga un servidor MCP se confinan al workspace activo igual que las nuestras.
- Los secretos no salen del backend: ni en la API, ni en los logs, ni en el AI Development Log.

---

## 6. Pendientes

- Soporte de OAuth para servidores remotos.
- Herramientas MCP disponibles para el usuario final (hoy solo para los agentes).
- Límite de herramientas MCP expuestas por agente y registro de su uso.
