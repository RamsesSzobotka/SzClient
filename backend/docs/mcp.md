# MCP en SzClient

SzClient consume servidores **MCP** (Model Context Protocol) de terceros. Guarda sus definiciones en
el formato OpenCode (`mcp.servers.<nombre>`), mantiene las conexiones, expone sus herramientas a los
agentes y muestra el estado de cada servidor en la API y en el panel de contexto.

Archivo único de configuración: `backend/core/config/config.json` (local, en `.gitignore`).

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

Si `config.json` no existe, el backend crea uno genérico con secciones `mcp` e `indexing` vacías
(vea `core/config/public_config.py`). Esto permite arrancar sin configuración previa.

Una definición también puede escribirse completa en JSON (`type`, `command`/`url`, `cwd`,
`environment`/`headers`, `disabled`, `timeout`) en lugar de los campos por tipo. Es la vía de la
pestaña **Avanzado** de la aplicación y equivale a la definición guardada; al guardar se usa la
pestaña activa.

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
          "LOG_LEVEL": "info"
        },
        "disabled": false
      },
      "context7": {
        "type": "remote",
        "url": "https://mcp.context7.com/mcp",
        "headers": {
          "Authorization": "Bearer sk-real-key"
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
| `environment` | No | Variables del entorno del proceso; admiten referencias `{env:NOMBRE}` |
| `disabled` | No | `true` deja el servidor configurado pero sin conexión. Por defecto `false` |
| `timeout` | No | Tiempos específicos del servidor |

### 2.2 Servidor remoto (transporte Streamable HTTP)

SzClient se conecta al endpoint con el cliente HTTP del SDK y cabeceras opcionales.

| Campo | Obligatorio | Descripción |
|---|---|---|
| `type` | Sí | `"remote"` |
| `url` | Sí | Endpoint HTTP absoluto |
| `headers` | No | Cabeceras HTTP enviadas al endpoint; admiten referencias `{env:NOMBRE}` para compatibilidad |
| `disabled` | No | `true` deja el servidor configurado pero sin conectar |
| `timeout` | No | Tiempos específicos del servidor |

OAuth queda fuera del alcance actual: por ahora se autentica con cabeceras y variables de entorno.

Las cabeceras son opcionales: sin ninguna, la definición usa `headers: {}`. La interfaz permite
escribir el valor real (incluyendo API keys y tokens). El archivo `config.json` es local y está
en `.gitignore`, así que los secretos se guardan directamente ahí. Para compatibilidad, también se
admiten referencias `{env:NOMBRE}` que se resuelven desde el entorno del proceso.

### 2.3 Secretos y variables de entorno

Los valores de cabeceras se guardan **literalmente** en `config.json`. El archivo es local
(no se versiona) y se crea automáticamente si falta.

Para compatibilidad con configuraciones existentes, se admiten referencias `{env:NOMBRE}` en
cabeceras y en `environment` de servidores locales. Al conectar, el backend sustituye cada
referencia por el valor de la variable de entorno; si la variable no existe o está vacía, la
conexión pasa a `error` con `Falta la variable NOMBRE en el entorno.`

Los valores con saltos de línea (`\n` o `\r`) se rechazan con `422` tanto al guardar como al
probar la conexión.

### 2.4 Accesos por agente

Los accesos viven en la tabla `agent_configs` (`allowed_tools` y `use_mcp`) y se editan por API.
`use_mcp` es un booleano: true da al agente las herramientas de todos los servidores MCP
configurados; false, ninguna. No hay lista de servidores por agente. El agente Plan es de solo
lectura y no recibe herramientas MCP. La UI consulta los accesos con `GET /agent-permissions` y los
cambia con `PUT /agents/{id}/permissions`.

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

Las herramientas MCP se suman al catálogo del agente en cada ejecución solo si su `use_mcp` es true.
Sus llamadas no piden aprobación del usuario: los permisos del agente son el control de acceso. El
agente principal y los subagentes deciden cada uno con su propio `use_mcp`.

---

## 4. API

| Método | Ruta | Qué hace |
|---|---|---|
| `GET` | `/mcp/servers` | Lista definiciones con `status`, `error` y `tools` |
| `POST` | `/mcp/servers` | Crea un servidor con `{name, server}` y devuelve su estado |
| `POST` | `/mcp/servers/test` | Prueba una definición sin guardarla; devuelve `ok`, `error` y las herramientas |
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
- Todos los endpoints requieren una sesión autenticada.

### 4.1 Prueba de conexión

`POST /mcp/servers/test` comprueba una definición sin guardarla:

```json
// petición
{ "name": "MiServidor", "server": { "type": "remote", "url": "https://mcp.ejemplo.com" } }

// respuesta (200)
{ "ok": true, "error": null, "tools": ["MiServidor_echo"] }
```

Abre una conexión temporal, lista el catálogo y la cierra siempre; no registra el servidor, no toca
`config.json` ni reconcilia las conexiones existentes. Un fallo de conexión responde `200` con
`ok: false` y el motivo en `error` (por ejemplo, una variable de entorno ausente o vacía). Valida el
esquema de la definición: un cuerpo inválido responde `422`. Los `tools` son los nombres expuestos
(`<servidor>_<herramienta>`).

---

## 5. Seguridad

- Un servidor MCP local puede ejecutar código en la máquina. Solo se debe habilitar bajo decisión
  explícita del usuario.
- Las herramientas MCP se exponen solo a agentes con `use_mcp` true; los subagentes no heredan el
  permiso del agente principal.
- El agente Plan no recibe herramientas MCP.
- `config.json` contiene secretos literales y está en `.gitignore`; no debe subirse a repositorios
  compartidos.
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
  caída del proceso, servidor remoto Streamable HTTP levantado en el mismo test y guardado de
  cabeceras literales en `config.json` con conexión real.
- `backend/tests/test_mcp_api.py`: CRUD, estado en la API, permisos `use_mcp`, cabeceras literales
  (alta, edición, varias cabeceras, valor no sensible y saltos de línea) y prueba de conexión sin
  persistencia.

El servidor MCP mínimo de prueba está en `backend/tests/fixtures/mcp_test_server.py`. Se puede
verificar su handshake, catálogo y respuesta con `uv run pytest tests/test_mcp_test_server.py`.