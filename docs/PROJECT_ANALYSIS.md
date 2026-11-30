# OllamaRagInterface — Análisis Completo del Proyecto

> **Fecha:** 2026-11-26  
> **Versión analizada:** Código actual (commit HEAD)  
> **Propósito:** Registro técnico para migración a v2 mejorada conservando lo bueno

---

## 1. Resumen Ejecutivo

**OllamaRagInterface** es una interfaz web local (FastAPI + vanilla JS) para chatear con modelos **Ollama** con capacidades **RAG**, **agente con tool-calling**, **memoria persistente por modelo** y **gestión de workspaces/proyectos**. Todo corre localmente; sin dependencias cloud.

**Stack principal:**
- Backend: FastAPI (Python 3.12+), Uvicorn
- Base de datos: SQLite (chats, workspaces, cambios, manifiestos) + ChromaDB (embeddings vectoriales)
- LLM/Embeddings: Ollama (HTTP API local)
- Búsqueda web: SearXNG (instancia local)
- Frontend: HTML/CSS/JS vanilla (ES modules), `marked.js` + `DOMPurify`
- Despliegue: `docker-compose.yml` incluido (Ollama + SearXNG + App)

---

## 2. Arquitectura y Estructura de Código

```
app/
├── main.py                    # FastAPI app, routers, static files
├── config.py                  # Pydantic Settings (centralizado, .env, dirs auto-creados)
├── models/schemas.py          # Pydantic models (requests/responses)
├── core/db.py                 # SQLite + ChromaDB singletons + migraciones ALTER TABLE
├── routers/
│   ├── chat.py                # /api/chat (SSE streaming), regenerar, aprobaciones, chats CRUD
│   ├── workspace.py           # Proyectos, archivos, búsqueda, cambios, memoria, index status
│   ├── settings.py            # System prompt (preferencias), reescritura asistida por LLM
│   └── models.py              # Listar modelos Ollama
├── services/
│   ├── ollama_client.py       # Cliente HTTP sync/async con pooling, num_ctx, embeddings, chat_once, chat_stream
│   ├── rag.py                 # Indexación (chunking, extractores PDF/DOCX/HTML), búsqueda vectorial, manifiesto mtime+size
│   ├── history.py             # Chats/mensajes SQLite, uso de contexto, regeneración
│   ├── prompt.py              # System prompt + builder de mensajes (instrucciones + herramientas + RAG + memoria + adjunto)
│   ├── workspace.py           # WorkspaceManager (rutas seguras, listar/leer/escribir/borrar/buscar, cambios, registro BD)
│   └── agent/
│       ├── tools.py           # 14 tool definitions (JSON schema) para tool-calling
│       ├── executor.py        # Implementación de cada tool (RAG, web, memoria, archivos, workspace, run_command)
│       └── stream.py          # Loop de tool-calling (max 30 rondas), aprobación humana para run_command, checkpoint memoria
static/
├── index.html                 # SPA shell
├── css/style.css              # Estilos (CSS variables, responsive, accesible)
├── js/app.js                  # Orquestación frontend (estado, eventos, flujos)
├── js/api.js                  # Fetch wrappers tipados (endpoints)
├── js/ui.js                   # Renderizado DOM puro (burbujas, markdown, toasts, paneles)
└── vendor/                    # marked.min.js, purify.min.js (locales, sin CDN)
tests/                         # 14 archivos pytest (API, RAG, agente, workspace, memoria, Ollama client)
data/                          # Runtime: chroma/, chats.db, memoria/, uploads/, generated/, system_prompt.json
```

---

## 3. Funcionalidades Principales (Detalle Técnico)

### 3.1 Chat con Streaming SSE (`/api/chat`)

| Característica | Implementación |
|----------------|----------------|
| **Streaming** | `StreamingResponse` text/event-stream, yield por token + thinking |
| **Adjuntos** | Indexa en background + inyecta en contexto (≤ 12k chars, formatos RAG) |
| **Regenerar** | POST `/api/chats/{id}/regenerate` con mismo/diferente modelo |
| **Historial** | Persistente por `chat_id` + `workspace_id` opcional |
| **Uso de contexto** | Tokens / `num_ctx` del modelo (%) via `ollama_client.num_ctx()` |
| **Cancelación** | `AbortController` en frontend, limpieza server-side (`GeneratorExit`) |
| **Persistencia turno** | Guarda aunque se corte (cortada=1), `checkpoint_memoria` en background |

**Flujo servidor (`_stream` en `chat.py`):**
1. Valida modelo existe en Ollama
2. RAG previo (`_contexto`) + memoria (`memoria_contexto`)
3. `prompt.build_messages()` → system + historial + adjunto + chunks + memoria + workspace
4. `agent.stream()` → async generator (thinking, token, tool, aprobacion, uso, aviso, fin)
5. Persiste intercambio (`history.save_exchange`)
6. Lanza `checkpoint_memoria` (fire-and-forget)

### 3.2 RAG Híbrido (ChromaDB + Manifiesto SQLite)

| Componente | Detalle |
|------------|---------|
| **Collections** | `workspace_{id}` (proyecto activo), `documentos` (global), `memorias` (por modelo) |
| **Indexación incremental** | Manifiesto SQLite `index_files` (mtime + size) → salta sin cambios |
| **Extractores** | `pypdf` (PDF), `python-docx` (DOCX), `BeautifulSoup` (HTML), texto plano (resto) |
| **Chunking** | Fixed-size 2000 chars, overlap 200 (config `CHUNK_SIZE`/`CHUNK_OVERLAP`) |
| **Búsqueda** | Cosine similarity, `top_k=5`, combina workspace + global + memoria (si modelo) |
| **Formatos soportados** | 40+ extensiones + nombres sin extensión (Dockerfile, Makefile, README, etc.) |
| **Exclusiones** | `.git`, `node_modules`, `__pycache__`, `.venv`, secretos (`*.key`, `*.pem`, `.env*`), binarios, locks |

**Funciones clave (`rag.py`):**
- `index_folder(ruta, workspace_id)` — indexa carpeta completa, limpia eliminados
- `index_file(ruta, modelo, workspace_id)` — archivo único (subida/agente)
- `search(consulta, k, modelo, workspace_id)` — búsqueda unificada
- `rebuild(ruta, workspace_id)` — reconstruye desde cero
- `listar_documentos(workspace_id)` — lista con chunks, origen, existe
- `vaciar_indice(workspace_id)` — borra colección + manifiesto

### 3.3 Agente con Tool-Calling (14 Herramientas)

#### Tools Definidas (`agent/tools.py`):

| Tool | Descripción | Parámetros |
|------|-------------|------------|
| `search_rag` | Busca en docs indexados + subidas + memoria privada | `query: string` |
| `web_search` | Busca en Internet (SearXNG) | `query: string` |
| `write_memory` | Crea/actualiza memoria `.txt` privada del modelo | `nombre: string, contenido: string` |
| `list_memory` | Lista archivos `.txt` de memoria del modelo | — |
| `read_memory` | Lee archivo `.txt` de memoria del modelo | `nombre: string` |
| `write_file` | Escribe en `data/generated/` (indexable) | `ruta: string, contenido: string` |
| `workspace_get` | Devuelve proyecto activo y ruta absoluta | — |
| `workspace_list` | Lista archivos/carpetas del proyecto | `path?: string` |
| `workspace_read` | Lee archivo del proyecto (confinado a raíz) | `path: string` |
| `workspace_write` | Crea/sobrescribe archivo en proyecto | `path: string, content: string` |
| `workspace_create_directory` | Crea carpeta en proyecto | `path: string` |
| `workspace_search` | Busca por nombre/contenido en proyecto | `query: string, include_content?: boolean` |
| `workspace_delete` | Elimina archivo (requiere `confirm=true`) | `path: string, confirm: boolean` |
| `workspace_changes` | Lista cambios del agente en este proyecto | — |
| `run_command` | **Ejecuta comando en raíz del proyecto (requiere aprobación humana)** | `comando: string` |

#### Loop de Ejecución (`agent/stream.py`):

```python
# Pseudocódigo simplificado
for ronda in 1..MAX_ROUNDS (30):
    stream = ollama_client.chat_stream(modelo, conversation, tools=TOOLS)
    async for tipo, valor in stream:
        if tipo == "tool_call": llamadas.append(valor)
    if not llamadas: yield tokens; return
    
    conversation.append(assistant_msg_with_tool_calls)
    for llamada in llamadas:
        if llamada.name == "run_command":
            # SSE "aprobacion" → espera Future resuelto por POST /api/chat/aprobacion
            autorizado = await wait_for_approval(id, timeout=300s)
            if autorizado: resultado = ejecutar_comando(comando)
            else: resultado = {"ok": False, "error": "denegado por el usuario"}
        else:
            resultado = await _execute(llamada.name, argumentos, modelo, chat_id)
        conversation.append(tool_result_msg)
```

**Checkpoint de Memoria (`executor.py:203`):**
- Al cerrar turno, LLM evalúa intercambio + memoria actual
- Decide `guardar: true/false` + `recuerdos: [{nombre, contenido}]`
- Solo guarda: gustos, preferencias, decisiones, hechos duraderos
- Nunca rompe la respuesta (silencioso, fire-and-forget)

### 3.4 Gestión de Workspaces/Proyectos (`workspace.py`)

| Operación | Endpoint | Detalle |
|-----------|----------|---------|
| Abrir existente | `POST /api/workspace` | Registra en SQLite + indexa background |
| Crear nuevo | `POST /api/workspaces/new` | `mkdir -p` dentro de carpeta padre |
| Reabrir registrado | `POST /api/workspace/open` | Por `workspace_id`, aunque unidad desconectada |
| Relocate | `POST /api/workspace/relocate` | Reapunta path (cambio letra unidad/movimiento) |
| Árbol archivos | `GET /api/workspace/tree?path=` | Lista con tipo, tamaño, modificado, excluido |
| Leer archivo | `GET /api/workspace/file?path=` | Límite 2MB, rechaza binarios |
| Escribir archivo | `POST /api/workspace/file` | Atómico (temp + replace), log cambio + indexa si aplica |
| Borrar archivo | `DELETE /api/workspace/file?path=&confirm=true` | Solo archivos, log + borra de índice |
| Buscar | `GET /api/workspace/search?query=&include_content=` | Por nombre + opcional contenido (grep simple) |
| Cambios | `GET /api/workspace/changes?chat=&limite=` | Diffs unificados, filtrado por chat |
| Memoria modelo | `GET /api/memoria?modelo=` | Lista `.txt` de `data/memoria/{modelo}/` |
| Estado herramientas | `GET /api/tools/status` | RAG, Web, Memory, Workspace files (booleanos) |
| Reveal | `POST /api/workspace/reveal` | Abre carpeta en explorador SO (`startfile`/`open`/`xdg-open`) |
| Selector FS | `GET /api/fs?ruta=` | Navegación unidades + carpetas (para modales) |
| Index status | `GET /api/index/status?workspace_id=` | Progreso indexación thread-safe |

**Seguridad de rutas (`WorkspaceManager`):**
- `resolve_rel()` → ruta absoluta dentro de raíz o `None` si escapa
- `_dentro(target, root)` → `target.relative_to(root)` (resuelve symlinks)
- `_obligar()` → lanza `WorkspaceError` (HTTP 400) si inválido
- Todas las ops validan disponibilidad (`require_available()`)

### 3.5 Memoria Privada por Modelo

- Directorio: `data/memoria/{modelo_urlencoded}/*.txt`
- `quote(modelo, safe="-_.()@+")` para safe en Windows
- Herramientas: `write_memory`, `list_memory`, `read_memory` (aisladas por modelo)
- Checkpoint automático decide qué persistir
- UI: pestaña "Memoria" en configuración

### 3.6 Preferencias / System Prompt

- Archivo: `data/system_prompt.json` → `{"prompt": "..."}`
- `GET/PUT /api/settings/system-prompt`
- **Reescritura asistida** (`POST /api/settings/system-prompt/mejorar`):
  - LLM formatea en categorías: **ROL**, **COMPORTAMIENTO**, **ACTITUD**
  - Prompt estricto (`prompt.py:104-138`) → valida formato salida
  - Fallback: devuelve original si falla

### 3.7 Base de Datos (SQLite)

```sql
-- Chats
CREATE TABLE chats (
    id TEXT PRIMARY KEY,
    titulo TEXT NOT NULL,
    creado TEXT NOT NULL,
    workspace_id TEXT,
    modelo TEXT,
    tokens_contexto INTEGER
);

-- Mensajes
CREATE TABLE mensajes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id TEXT NOT NULL,
    rol TEXT NOT NULL,
    contenido TEXT NOT NULL,
    creado TEXT NOT NULL,
    thinking TEXT,
    thinking_ms INTEGER,
    cortada INTEGER
);

-- Workspaces
CREATE TABLE workspaces (
    id TEXT PRIMARY KEY,              -- sha256(path)[:12]
    workspace_name TEXT NOT NULL,
    workspace_path TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL,
    last_opened TEXT
);

-- Estado workspace actual
CREATE TABLE workspace_state (
    id TEXT PRIMARY KEY,              -- 'current'
    workspace_id TEXT,
    updated_at TEXT NOT NULL
);

-- Cambios del agente
CREATE TABLE workspace_changes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id TEXT NOT NULL,
    path TEXT NOT NULL,
    accion TEXT NOT NULL,             -- creado/modificado/eliminado/carpeta-creada
    created_at TEXT NOT NULL,
    chat_id TEXT,
    diff TEXT                         -- diff unificado compacto
);

-- Manifiesto indexación
CREATE TABLE index_files (
    workspace_id TEXT NOT NULL,
    path TEXT NOT NULL,
    mtime REAL NOT NULL,
    size INTEGER NOT NULL,
    indexed_at TEXT NOT NULL,
    PRIMARY KEY (workspace_id, path)
);
```

---

## 4. Puntos Fuertes (Conservar en v2)

1. **Arquitectura limpia**: Separación routers/services/models/config, sin dependencias circulares
2. **Config centralizada** (`config.py`): Pydantic Settings, dirs auto-creados, exclusiones robustas
3. **Indexación incremental inteligente**: mtime+size en SQLite evita re-embeddings innecesarios
4. **Workspaces aislados + globales**: Chroma collections por workspace + fallback global + memoria por modelo
5. **Tool-calling real con aprobación humana**: `run_command` nunca se ejecuta sin OK del usuario (SSE + Future)
6. **Checkpoint de memoria automático**: LLM auto-evalúa qué guardar al final de cada turno
7. **Rutas seguras**: `WorkspaceManager` valida `_dentro(target, root)` en cada operación (symlinks resueltos)
8. **Streaming robusto**: Maneja cancelación, timeouts, reconexión, persiste turno aunque se corte
9. **Frontend sin build step**: ES modules nativos, CSS variables, accesible (ARIA), responsive
10. **Tests amplios**: 14 archivos pytest cubriendo API, RAG, agente, workspace, memoria, Ollama client

---

## 5. Áreas de Mejora (Para v2)

| Área | Detalle | Prioridad |
|------|---------|-----------|
| **Autenticación/Autorización** | Ninguna (single-user local). Para multi-usuario necesitaría auth + aislamiento de datos | Alta |
| **Observabilidad** | Solo `logging.basicConfig`. Falta: structured logs, métricas (Prometheus), tracing | Media |
| **Manejo de errores** | Algunos `except Exception` genéricos; mejorar tipado de errores y user-facing messages | Media |
| **Rate limiting / Quotas** | No hay límites de requests, tokens, tamaños de upload | Media |
| **Migraciones DB** | `ALTER TABLE` inline en `db.py`; mejor usar Alembic | Alta |
| **Config de modelos** | Hardcoded `chat_model`/`embed_model` en settings; permitir override por chat/workspace | Media |
| **Chunking semántico** | Actual: fixed-size + overlap. Podría usar `langchain.text_splitter` o similar | Baja |
| **Búsqueda híbrida** | Solo vectorial (cosine). Añadir BM25 / full-text para keywords exactos | Alta |
| **Streaming de tools** | Tool calls y resultados no se streamean progresivamente (solo tokens) | Media |
| **Frontend state** | Estado global `state` + localStorage; para app mayor considerar store (signals/Proxy) | Media |
| **Docker** | `docker-compose.yml` existe pero no hay `Dockerfile` de la app | Alta |
| **i18n** | Solo español en UI y prompts | Baja |

---

## 6. UI/UX — Especificaciones Detalladas de la Interfaz Actual

> **Objetivo:** Replicar y mejorar en v2. Cada componente documentado con comportamiento, estados, accesibilidad y datos.

### 6.1 Layout General

```
┌─────────────────────────────────────────────────────────────────────┐
│  .layout (display: grid, grid-template-columns: 280px 1fr 320px)   │
│  ├── aside.panel (sidebar izq: chats + nuevo chat + config)        │
│  ├── main.panel-central (chat: header + mensajes + composer)       │
│  └── aside#panel-contexto (panel der: contexto + herramientas)     │
└─────────────────────────────────────────────────────────────────────┘
```

**Breakpoints:**
- `≤ 860px`: Panel contexto → drawer flotante (inicia oculto, `aria-expanded="false"`)
- `≤ 640px`: Sidebar → colapsable (icono solo), estado en `localStorage.sidebar-colapsado`

**CSS Variables (`style.css:1-50`):**
```css
:root {
  --bg: #0b0d10; --bg-elev: #111418; --fg: #e8eaed; --fg-muted: #9aa4b2;
  --accent: #00d4aa; --accent-dim: #00b896; --danger: #ff6b6b;
  --border: #232830; --radius: 10px; --radius-sm: 6px;
  --shadow: 0 4px 24px rgba(0,0,0,.4); --font-sans: system-ui, sans-serif;
  --font-mono: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
}
```

---

### 6.2 Sidebar Izquierda (`.panel`)

#### 6.2.1 Header Marca + Toggle
```html
<div class="marca"><h1>SzAI</h1></div>
<button id="btn-toggle" aria-label="Contraer/Expandir" aria-expanded="true">
  <svg>...icono cuadrado con barra vertical...</svg>
</button>
```
- **Estados:** `panel.colapsado` → solo iconos, `aria-expanded` toggleado
- **Persistencia:** `localStorage.sidebar-colapsado` ("1"/"0")

#### 6.2.2 Botón Nuevo Chat
```html
<button id="btn-nueva" aria-label="Nuevo chat">
  <svg class="solo-colapsado">+</svg>
  <span>Nuevo chat</span>
</button>
```
- En colapsado: solo SVG (clase `.solo-colapsado`)

#### 6.2.3 Lista de Chats (`#lista-chats`)
```html
<ul id="lista-chats">
  <!-- Renderizado por ui.js:renderChats() -->
  <li data-chat-id="uuid" class="activo">
    <span class="chat-titulo">Título del chat</span>
    <span class="chat-proyecto">Proyecto / General</span>
    <button class="btn-eliminar" aria-label="Eliminar">🗑</button>
  </li>
</ul>
```
- **Click** → selecciona chat (carga mensajes, cambia `state.chatId`)
- **Hover** → muestra botón eliminar
- **Contexto:** Muestra nombre del proyecto (desde `state.proyectos` map)

#### 6.2.4 Botón Configuración
```html
<button id="btn-configuracion" aria-label="Abrir configuración">
  <svg>...engranaje complejo...</svg>
  <span>Configuración</span>
</button>
```
- Abre modal `#dlg-configuracion`

---

### 6.3 Panel Central (`.panel-central`)

#### 6.3.1 Header Chat (`.cabecera-chat`)
```html
<header class="cabecera-chat">
  <span id="chat-titulo">Nuevo chat</span>
  <div class="proyecto-actual">
    <button id="btn-proyecto" aria-label="Abrir proyecto">
      <svg>📁</svg>
      <span id="proyecto-nombre">Abrir proyecto</span>
    </button>
    <button id="btn-recientes" aria-label="Proyectos recientes">
      <svg>▼</svg>
    </button>
  </div>
  <button id="btn-contexto" aria-label="Mostrar contexto" aria-expanded="true">
    <svg>📋</svg>
    <span>Contexto</span>
  </button>
</header>
```

**Estados:**
- `btn-proyecto`: texto = nombre workspace activo o "Abrir proyecto"
- `btn-recientes`: click → context-menu con lista `state.proyectos` + "Nuevo proyecto…"
- `btn-contexto`: toggle panel derecho (`.oculto` class), `aria-expanded`

#### 6.3.2 Banner Proyecto (`#banner-proyecto`)
```html
<div id="banner-proyecto" class="banner" role="status" hidden></div>
```
- Muestra toasts de estado proyecto (indexando, reconectado, etc.)

#### 6.3.3 Contenedor Mensajes (`#mensajes`)
```html
<div id="mensajes">
  <!-- Burbujas renderizadas por ui.js:renderMensajes() -->
  <div class="msg user" data-id="msg-1">
    <div class="msg-avatar">👤</div>
    <div class="msg-burbuja">
      <div class="msg-contenido">Texto del usuario</div>
    </div>
  </div>
  <div class="msg assistant" data-id="msg-2" data-modelo="llama3.2">
    <div class="msg-avatar">🤖</div>
    <div class="msg-burbuja">
      <div class="msg-contenido"><!-- Markdown renderizado --></div>
      <div class="msg-meta">
        <span class="msg-modelo">llama3.2</span>
        <button class="btn-regenerar" aria-label="Regenerar">↻</button>
        <button class="btn-copiar" aria-label="Copiar">📋</button>
      </div>
    </div>
  </div>
  <!-- Thinking en vivo -->
  <div class="msg assistant thinking-vivo">
    <div class="thinking-burbuja">
      <span class="thinking-puntos">●●●</span>
      <pre class="thinking-texto"></pre>
    </div>
  </div>
</div>
```

**Comportamiento scroll:** Auto-scroll al fondo en token nuevo (`cont().scrollTop = cont().scrollHeight`)

#### 6.3.4 Aviso Documentos (`#aviso-docs`)
```html
<div id="aviso-docs" class="aviso" hidden></div>
```
- Muestra: "archivo adjunto no disponible", "truncado a 12k chars", etc.

#### 6.3.5 Composer (`#form-chat`)
```html
<form id="form-chat">
  <textarea id="entrada" rows="2" placeholder="Escribe tu mensaje…"></textarea>
  <div class="composer-pie">
    <select id="modelo" title="Modelo">
      <option value="llama3.2">llama3.2</option>
      <!-- poblado por getModels() -->
    </select>
    <span id="uso-contexto" class="uso-contexto nivel-bajo" 
          title="Uso de contexto del modelo" aria-live="polite">
      0 (0%)
    </span>
    <button type="submit" aria-label="Enviar" title="Enviar">
      <svg class="ico-enviar">▶</svg>
      <svg class="ico-parar" hidden>■</svg>
    </button>
  </div>
</form>
```

**Estados composer:**
- `formulario.enviando` → textarea disabled, icono enviar → parar (`.ico-parar` visible)
- `Enter` envía, `Shift+Enter` nueva línea
- Click en parar → `AbortController.abort()` → cancela stream

**Uso contexto (`.uso-contexto`):**
- Clases: `.nivel-bajo` (≤50%), `.nivel-medio` (50-80%), `.nivel-alto` (>80%)
- Actualizado por evento SSE `uso` + `getChatMessages` al cerrar

---

### 6.4 Panel Derecho Contexto (`#panel-contexto`)

```html
<aside id="panel-contexto" class="panel-contexto oculto">
  <div class="panel-contexto-cabecera">
    <h2>Contexto</h2>
    <button id="btn-contexto-cerrar" class="icon-button" aria-label="Cerrar contexto">
      <svg>✕</svg>
    </button>
  </div>

  <!-- Sección Proyecto -->
  <section class="contexto-seccion">
    <span class="contexto-etiqueta">Proyecto</span>
    <strong id="context-proyecto">Sin proyecto</strong>
    <small id="context-ruta">Sin proyecto</small>
    <div class="proyecto-acciones">
      <button id="btn-revelar" type="button">Abrir carpeta</button>
    </div>
  </section>

  <!-- Sección Modelo -->
  <section class="contexto-seccion">
    <span class="contexto-etiqueta">Modelo</span>
    <strong id="context-modelo">—</strong>
    <small>Ollama local</small>
  </section>

  <!-- Sección Herramientas -->
  <section class="contexto-seccion">
    <span class="contexto-etiqueta">Herramientas</span>
    <ul class="herramientas">
      <li><span class="estado-punto activo"></span>Búsqueda RAG</li>
      <li><span class="estado-punto activo"></span>Búsqueda web</li>
      <li><span class="estado-punto activo"></span>Memoria</li>
      <li><span class="estado-punto activo"></span>Archivos del proyecto</li>
    </ul>
  </section>

  <!-- Sección Cambios -->
  <section class="contexto-seccion contexto-cambios">
    <div class="contexto-cambios-cabecera">
      <span class="contexto-etiqueta">Cambios de este chat</span>
      <span id="cambios-contador" class="contexto-contador">0</span>
    </div>
    <ul id="lista-cambios" class="cambios">
      <li class="vacio">Sin cambios en esta conversación</li>
    </ul>
    <button id="btn-mas-cambios" type="button" class="ghost" hidden>Ver más</button>
  </section>
</aside>
```

**Estados herramientas (`.estado-punto`):**
- `.activo` (verde) / `.inactivo` (gris) / `.error` (rojo)
- Actualizados por `getToolsStatus()` → `renderToolsStatus()`

**Cambios (`renderCambios`):**
- Cada item: `path`, `accion` (icono: ➕/✏️/🗑/📁), `fecha`, `diff` (tooltip/click)
- Contador badge en header

---

### 6.5 Modal Configuración (`#dlg-configuracion`)

```html
<dialog id="dlg-configuracion" class="modal modal-config">
  <div class="modal-cabecera">
    <div>
      <span class="modal-kicker">Preferencias</span>
      <h2>Configuración</h2>
    </div>
    <button id="config-cerrar" class="icon-button" aria-label="Cerrar">
      <svg>✕</svg>
    </button>
  </div>
  <div class="config-layout">
    <nav class="config-nav" aria-label="Secciones">
      <button class="config-tab activo" data-config-tab="prompt" aria-selected="true">Preferencias</button>
      <button class="config-tab" data-config-tab="memoria" aria-selected="false">Memoria</button>
    </nav>
    <div class="config-contenido">
      <!-- Panel Preferencias -->
      <section class="config-panel activo" data-config-panel="prompt">
        <div class="config-panel-cabecera">
          <div><h3>Preferencias</h3><p>Preferencias personales...</p></div>
          <svg>...icono documento...</svg>
        </div>
        <form id="form-prompt">
          <label for="system-prompt">Tus preferencias</label>
          <textarea id="system-prompt" rows="12" placeholder="Escribe aquí tus preferencias..."></textarea>
          <div class="prompt-footer">
            <span id="prompt-estado" role="status"></span>
            <button type="submit">Guardar cambios</button>
            <button type="button" id="btn-mejorar-preferencias">Mejorar preferencias</button>
          </div>
        </form>
      </section>

      <!-- Panel Memoria -->
      <section class="config-panel" data-config-panel="memoria" hidden>
        <div class="config-panel-cabecera">
          <div><h3>Memoria del modelo</h3><p>Archivos .txt privados...</p></div>
          <svg>...icono carpeta...</svg>
        </div>
        <small id="memoria-modelo" class="memoria-modelo"></small>
        <div id="memoria-nodos" class="memoria-nodos" aria-live="polite"></div>
      </section>
    </div>
  </div>
</dialog>
```

**Flujo Preferencias:**
1. Abre modal → `cargaSystemPrompt()` → GET `/api/settings/system-prompt`
2. Edita → Submit → PUT `/api/settings/system-prompt` → toast "Cambios guardados"
3. "Mejorar preferencias" → POST `/api/settings/system-prompt/mejorar` con modelo actual
   - Si cambia: "Preferencias mejoradas; aún no guardadas"
   - Si igual: "No se pudo mejorar; revisa modelo/texto"

**Flujo Memoria:**
1. Click tab "Memoria" → `cargarMemoria()` → GET `/api/memoria?modelo=`
2. Renderiza lista archivos `.txt` con botones leer/borrar
3. Actualiza al cambiar modelo en selector principal

---

### 6.6 Modal Selector de Carpeta (`#dlg-ruta`)

```html
<dialog id="dlg-ruta" class="modal">
  <h3 id="fs-titulo">Elegir carpeta</h3>
  <div id="fs-unidades" class="fs-unidades">
    <!-- Botones unidades: C:\, D:\, /media, /mnt, ~ -->
  </div>
  <input id="fs-ruta" aria-label="Ruta de la carpeta" spellcheck="false">
  <input id="fs-nombre" placeholder="Nombre del proyecto" hidden>
  <ul id="fs-lista"></ul>
  <div class="fs-acciones">
    <button id="fs-cancelar">Cancelar</button>
    <button id="fs-seleccionar">Seleccionar</button>
  </div>
</dialog>
```

**Modos (`state.fsModo`):**
| Modo | Título | `fs-nombre` | Botón acción |
|------|--------|-------------|--------------|
| `workspace` | "Abrir proyecto" | hidden | "Seleccionar" |
| `new` | "Elegir carpeta padre del proyecto" | visible | "Crear" |
| `relocate` | "Reconectar proyecto" | hidden | "Seleccionar" |

**Navegación (`navegar(ruta)`):**
- GET `/api/fs?ruta=` → renderiza `#fs-lista` con carpetas (click → navegar)
- `fsSeq` descarta respuestas obsoletas (navegación rápida)
- Ruta manual en `#fs-ruta` + Enter → navega
- Fallback: ruta muerta → vuelve a raíz (`getFs("")`)

---

### 6.7 Toasts (`#toasts`)

```html
<div id="toasts"></div>
<!-- Toast renderizado por ui.js:toast(msg, error) -->
<div class="toast error">
  <span>Mensaje de error</span>
  <button aria-label="Cerrar">✕</button>
</div>
```
- Auto-dismiss 4s, click para cerrar, `role="alert"` si error

---

### 6.8 Interacciones Clave (Flujos de Usuario)

| Acción | Flujo Frontend | Backend |
|--------|----------------|---------|
| **Enviar mensaje** | `form-chat` submit → `postChat()` → SSE stream → `generaRespuesta()` handlers | `POST /api/chat` → `_stream()` → `agent.stream()` |
| **Regenerar** | Click 🔄 en burbuja → oculta anterior → `postRegen()` → stream | `POST /api/chats/{id}/regenerate` |
| **Aprobar comando** | SSE `aprobacion` → `tarjetaAprobacion()` modal → click Sí/No → `postAprobacion()` | `POST /api/chat/aprobacion` resuelve Future |
| **Cambiar modelo** | `select#modelo` change → `sincronizaContexto()` + `cargarMemoria()` | — |
| **Abrir proyecto** | `btn-proyecto` → `abreSelector("workspace")` → navegar → `abrirProyecto()` | `POST /api/workspace` + index background |
| **Crear proyecto** | `btn-recientes` → "Nuevo proyecto…" → `abreSelector("new")` → `crearProyecto()` | `POST /api/workspaces/new` |
| **Reconectar** | `btn-recientes` → proyecto no disponible → `reconectarProyecto()` | `POST /api/workspace/relocate` |
| **Ver memoria** | Config → tab Memoria → `cargarMemoria()` | `GET /api/memoria?modelo=` |
| **Mejorar prefs** | Config → "Mejorar preferencias" → `mejorarPreferencias()` | `POST /api/settings/system-prompt/mejorar` |

---

### 6.9 Accesibilidad (ARIA + Semántica)

| Elemento | Atributos ARIA |
|----------|----------------|
| `btn-toggle` | `aria-label`, `aria-expanded`, `title` |
| `btn-nueva` | `aria-label`, `title` |
| `btn-proyecto` | `aria-label`, `title` |
| `btn-recientes` | `aria-label`, `title` |
| `btn-contexto` | `aria-label`, `aria-expanded`, `title` |
| `btn-configuracion` | `aria-label`, `title` |
| `btn-contexto-cerrar` | `aria-label`, `title` |
| `config-cerrar` | `aria-label`, `title` |
| `config-tab` | `role="tab"`, `aria-selected`, `data-config-tab` |
| `config-panel` | `role="tabpanel"`, `hidden`, `data-config-panel` |
| `form-prompt` | `label` asociado, `role="status"` en `#prompt-estado` |
| `entrada` | `placeholder`, sin label visible (aria-label implícito por contexto) |
| `modelo` | `title`, `aria-label` implícito |
| `uso-contexto` | `aria-live="polite"`, `title` |
| `btn-enviar` | `aria-label`, `title` |
| `fs-ruta` | `aria-label`, `spellcheck="false"` |
| `toast` | `role="alert"` (error), `role="status"` (info) |
| `panel-contexto` | `aria-hidden` via `.oculto` class |
| `dlg-*` | `<dialog>` nativo, `showModal()`/`close()` |

**Navegación teclado:**
- `Tab`/`Shift+Tab` orden lógico
- `Escape` cierra modales/drawers
- `Enter`/`Space` activan botones
- `Arrow keys` en context-menu proyectos

---

### 6.10 Responsive & Temas

**Breakpoints (`style.css`):**
```css
@media (max-width: 860px) {
  .panel-contexto { position: fixed; right: 0; top: 0; height: 100vh; width: 320px; transform: translateX(100%); }
  .panel-contexto.oculto { transform: translateX(100%); }
  .panel-contexto:not(.oculto) { transform: translateX(0); box-shadow: var(--shadow); }
}

@media (max-width: 640px) {
  .layout { grid-template-columns: 1fr; }
  .panel { position: fixed; left: 0; top: 0; height: 100vh; z-index: 100; transform: translateX(-100%); }
  .panel:not(.colapsado) { transform: translateX(0); }
  .panel.colapsado { width: 56px; }
  .solo-colapsado { display: none; }
  .panel:not(.colapsado) .solo-colapsado { display: inline; }
}
```

**Tema:** Solo dark mode (variables CSS). Preparado para light mode añadiendo `[data-theme="light"]` override.

---

### 6.11 Renderizado Markdown (ui.js)

```javascript
// pintaMarkdown(elemento, texto)
// 1. marked.parse(texto, { async: false })
// 2. DOMPurify.sanitize(html, { ADD_ATTR: ['target'], ADD_TAGS: ['details', 'summary'] })
// 3. elemento.innerHTML = sanitizado
// 4. Syntax highlight: busca <pre><code class="language-*"> → Prism.js (si cargado) o deja plano
```

**Elementos soportados:** headers, listas, tablas, código (fenced + inline), blockquotes, details/summary, enlaces (target=_blank), imágenes, HR.

---

### 6.12 Estados de Carga y Feedback

| Componente | Loading | Success | Error |
|------------|---------|---------|-------|
| Enviar mensaje | Spinner en burbuja + icono parar | Tokens streaming + burbuja final | Toast rojo + burbuja "Error: ..." |
| Regenerar | Oculta anterior + spinner | Reemplaza burbuja | Restaura anterior + toast |
| Indexación | `#banner-proyecto` "Indexando X/Y" | Desaparece | Toast + banner error |
| Cambiar proyecto | Spinner en `btn-proyecto` | `toast("Proyecto: nombre")` | Toast error |
| Guardar prefs | Botón disabled "Guardando..." | "Cambios guardados" | Toast error |
| Mejorar prefs | Botones disabled "Mejorando..." | "Preferencias mejoradas" | Toast error |
| Aprobar comando | Tarjeta modal con spinner | Ejecuta + resultado en chat | Toast "La aprobación falló" |

---

## 7. Ideas para v2 Mejorada (Basado en Análisis)

### 7.1 Arquitectura
- **Plugin System**: Tools como entry-points → añadir/quitar sin tocar core
- **Multi-LLM Provider**: Interface `LLMClient` (Ollama, OpenAI, Anthropic, local)
- **WebSocket** en lugar de SSE (bidireccional, reconexión nativa, menos overhead)
- **Dockerfile app** + multi-stage build, healthchecks, non-root user

### 7.2 RAG Avanzado
- **Chunking semántico**: `RecursiveCharacterTextSplitter` / `SemanticChunker`
- **Búsqueda híbrida**: Vector (cosine) + BM25 (Tantivy/Whoosh) + Reranker (cross-encoder)
- **Query expansion**: HyDE, multi-query, step-back prompting
- **Knowledge Graph**: Entidades + relaciones (Neo4j/Kuzu) para preguntas complejas

### 7.3 Agente
- **Planificación explícita**: ReAct / Plan-and-Execute con checkpoints visibles en UI
- **Multi-agente**: Orquestador + especialistas (coder, researcher, reviewer)
- **Streaming de tools**: Progreso incremental de tool calls (no solo resultado final)
- **Human-in-the-loop granular**: Aprobación por tool, no solo `run_command`

### 7.4 Frontend Moderno
- **Framework**: React 19 / Svelte 5 / Vue 3.4 + TypeScript
- **Styling**: Tailwind v4 / UnoCSS + shadcn-ui / bits-ui
- **State**: Signals (@preact/signals, SolidJS, o TanStack Store)
- **Data fetching**: TanStack Query / SWR + optimistic updates
- **Components**: Radix UI / Headless UI / Ark UI (accesibles por defecto)
- **Build**: Vite + SWC, PWA, code-splitting por ruta

### 7.5 Colaboración
- **Compartir workspace/chat**: Link read-only / read-write (Yjs / Automerge CRDT)
- **Comentarios en código**: Anotaciones estilo GitHub PR en `workspace_changes`
- **Historial de versiones**: Git automático en workspace (commits por sesión agente)

### 7.6 Observabilidad & DevEx
- **Structured logging**: `structlog` + JSON + Loki/Grafana
- **Métricas**: Prometheus (`/metrics`) + Grafana dashboards
- **Tracing**: OpenTelemetry (spans: chat, tool, embed, index)
- **Tests E2E**: Playwright (flujos críticos: chat, index, workspace, approvals)
- **CI/CD**: GitHub Actions (lint, typecheck, test, build, release, deploy)

### 7.7 UX/UI Mejoras
- **Command Palette** (Cmd+K): Acciones rápidas, navegación, herramientas
- **Split view**: Chat + archivo lado a lado (diff, review)
- **Notebook mode**: Celdas código + markdown + output (estilo Jupyter)
- **Agent timeline**: Visualización pasos, tools, decisiones, checkpoints
- **Keyboard-first**: Atajos globales, vim mode opcional en composer
- **Themes**: Dark/Light/Auto + custom CSS variables en settings

---

## 8. Archivos Clave para Referencia Rápida

| Archivo | Qué Hace | Prioridad Lectura |
|---------|----------|-------------------|
| `app/config.py` | Toda la configuración (Pydantic Settings) | 🔴 Crítica |
| `app/services/rag.py` | Corazón del RAG (indexar, buscar, manifiesto) | 🔴 Crítica |
| `app/services/agent/executor.py` | Implementación de 14 tools | 🔴 Crítica |
| `app/services/agent/stream.py` | Loop tool-calling + aprobación + checkpoint | 🔴 Crítica |
| `app/routers/chat.py` | Endpoint principal streaming | 🔴 Crítica |
| `app/services/workspace.py` | FS seguro + registro workspaces | 🟠 Alta |
| `app/services/history.py` | Chats, mensajes, uso contexto | 🟠 Alta |
| `app/services/prompt.py` | System prompt builder + reescritura | 🟠 Alta |
| `app/services/ollama_client.py` | Cliente HTTP Ollama (sync/async) | 🟡 Media |
| `static/js/app.js` | Orquestación frontend | 🔴 Crítica |
| `static/js/api.js` | Fetch wrappers tipados | 🟠 Alta |
| `static/js/ui.js` | Renderizado DOM puro | 🟠 Alta |
| `static/index.html` | SPA shell + estructura | 🟡 Media |
| `static/css/style.css` | Estilos + variables + responsive | 🟡 Media |

---

## 9. Métricas del Código Actual

| Métrica | Valor |
|---------|-------|
| Líneas Python (app/) | ~4,500 |
| Líneas JS (static/js/) | ~2,200 |
| Líneas CSS | ~1,100 |
| Líneas HTML | ~170 |
| Tests (pytest) | 14 archivos, ~150 tests |
| Dependencias Python | 10 (requirements.txt) |
| Dependencias JS | 0 (vendor local) |
| Endpoints API | 22 |
| Tools agente | 14 |

---

## 10. Próximos Pasos Sugeridos

1. **Crear SDD para v2** (`/sdd-new ollama-rag-v2`) con este análisis como `explore`
2. **Definir specs**: Plugin system, multi-LLM, WebSocket, RAG híbrido, agent planning
3. **Diseñar UI v2**: Componentes, state management, theme system, accessibility audit
4. **Setup repo v2**: Monorepo (apps/api, apps/web, packages/shared) + Turborepo/Nx
5. **CI/CD base**: Lint (ruff, eslint), typecheck (pyright, tsc), test (pytest, vitest), build
6. **Migración incremental**: Estrangler fig pattern — v2 junto a v1, feature flags

---

> **Nota:** Este documento es la "fuente de verdad" para la migración. Actualízalo conforme avances en v2.