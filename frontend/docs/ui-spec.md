# Especificación de interfaz — SzClient

Documento de diseño del frontend. Define la estructura visual, los tokens y los componentes que se
implementarán en `frontend/src`. Referencia reutilizada de una versión anterior del proyecto y
adaptada a las reglas de SzClient.

- **Marca:** SzAI, glifo `✦`
- **Idioma:** español en toda la interfaz
- **Tema:** oscuro único, sin modo claro
- **Plataforma:** aplicación de escritorio. Ancho mínimo **1024px**; la interfaz ocupa la altura del
  viewport sin scroll global. Sin adaptaciones móviles
- **Stack:** Vite + React + TypeScript + Tailwind

---

## 1. Principios

1. Superficies planas separadas por bordes de 1px translúcidos.
2. Un único acento menta. El color no comunica jerarquía; el tamaño y el peso sí.
3. Densidad media-alta: la información importante a la vista, sin decoración.
4. Nada de gradientes decorativos, sombras de color ni animaciones de carga tipo spinner.
5. La interfaz muestra estado y envía acciones. No decide reglas de negocio.
6. Bordes rectos en la interfaz (4–6px). Solo las burbujas de chat son ampliamente redondeadas.

---

## 2. Tokens

Fuente única: variables CSS en `src/index.css`. Tailwind se mapea a ellas. Ningún componente
escribe un color literal.

### Superficies y texto

| Token | Valor | Uso |
|---|---|---|
| `--bg` | `#0d1015` | Fondo global |
| `--surface` | `#151a22` | Sidebar, composer, modales |
| `--surface-raised` | `#1c232e` | Controles, tarjetas, toasts |
| `--surface-hover` | `#242d39` | Hover de superficies |
| `--line` | `rgba(166,184,199,.14)` | Bordes de 1px |
| `--text` | `#edf2f4` | Texto principal |
| `--muted` | `#8f9baa` | Texto secundario |
| `--accent` | `#8de1d0` | Acento menta |
| `--accent-strong` | `#5bcbb7` | Estado activo |
| `--user` | `#315e73` | Burbuja del usuario |
| `--danger` | `#f08d8d` | Errores y acciones destructivas |
| `--info` | `#60a5fa` | Comandos en segundo plano |
| `--warn` | `#facc15` | Avisos |
| `--warn-2` | `#eeb77d` | Aviso secundario |

### Código y diffs

| Token | Valor |
|---|---|
| `--pre-bg` / `--pre-text` | `#0b0e13` / `#e2e8f0` |
| `--code-bg` / `--code-text` | `#27313d` / `#b9efe4` |
| `--thinking-bg` | `#10151c` |
| `--diff-add` | `#6ee7a8` |
| `--diff-del` | `#f87171` |
| `--diff-ctx` / `--diff-head` | `#7f8ea3` / `#64748b` |

### Medidas

| Token | Valor |
|---|---|
| `--gap` / `--gap-s` | 16px / 8px |
| `--radio` / `--radio-s` | 6px / 4px |
| `--radio-bubble` | 14px |
| `--radio-composer` | 8px |
| `--radio-modal` | 10px |
| `--pad-panel` | 18px |
| `--ancho-lectura` | 760px |
| `--panel-contexto` | 264px |
| `--ancho-composer` | 900px |

Radios específicos: paneles y tarjetas 6px, controles e inputs 4px, composer 8px, modales 10px.
**Solo las burbujas de chat** conservan 14px. Sin píldoras de 999px en ningún control de interfaz.

---

## 3. Tipografía

| Rol | Fuente | Tamaño / peso |
|---|---|---|
| Base | Segoe UI Variable / Aptos / system-ui | 16px, 400 |
| Marca `h1` | Georgia (serif) | 22px, `-.02em` |
| Estado vacío `h2` | Georgia (serif) | `clamp(24px, 3vw, 32px)`, 500 |
| Título de modal | Georgia (serif) | 24px, 500 |
| Etiqueta de sección | sans | 10px, 700, mayúsculas, `.12em` |
| Título de chat | sans | 13px, `--muted` |
| Controles | sans | 12px, 400–650 |
| Metadatos | sans | 11px |
| Código | mono | `.9em` |

Cuerpo del asistente: `line-height 1.62`, ancho `--ancho-lectura`. Burbuja: `1.55`.

---

## 4. Layout y shell

```
┌──────────┬────────────────────────────────────┬──────────────┐
│ sidebar  │ cabecera                           │ contexto     │
│ 250–284  ├────────────────────────────────────┤ 264          │
│          │ mensajes (único scroll)            │ (retraíble)  │
│          ├────────────────────────────────────┤              │
│          │ composer                           │              │
└──────────┴────────────────────────────────────┴──────────────┘
```

- Grid: `minmax(250px, 284px) 1fr 264px`, altura `100dvh`.
- Sidebar colapsada: `68px`. Contexto oculto: `0px`. Ambas variantes se combinan.
- No hay scroll global. El historial, los mensajes y el panel de contexto pueden scrollear de forma
  independiente; el composer permanece dentro del viewport.
- Chat y proyecto pertenecen a la misma sesión: un chat nuevo empieza sin proyecto y el selector de
  la cabecera permite asociarlo a esa conversación.
- El panel de contexto existe en `/chat`. La configuración se abre en un modal desde el sidebar.
- Única adaptación: bajo 1180px el selector de proyecto se limita a 220px y el botón Contexto pierde
  su texto. Por debajo de 1024px no se da soporte.

`AppShell` es dueño de sidebar, cabecera y toggle de contexto. Ninguna página los reimplementa.

---

## 5. Componentes

### 5.1 Sidebar

- Marca `✦ SzAI` en `--accent`, margen derecho para el botón colapsar.
- Botón colapsar absoluto arriba-derecha (28px).
- **Nuevo chat**: ancho completo, 40px, radio 6px, fondo transparente, sin borde, texto `--accent`,
  peso 650, icono y texto alineados a la izquierda, `:active` escala .98 y hover `--surface-hover`.
- **Documentos**: debajo de **Nuevo chat**, mismo alto y estilo base sin borde, icono de documento y
  texto alineados a la izquierda; en hover aclara el fondo y sube el texto a `--text`. Abre el modal
  de documentos. Con la sidebar colapsada ambos botones muestran sólo el icono centrado.
- El historial aparece debajo de **Documentos**, ocupa el espacio restante de la barra y tiene
  scroll propio. Ítems de 38px, radio 4px, 13px `--muted`, punto de 6px. Activo:
  `--surface-raised`, texto `--text`, punto relleno con glow menta.
- Cada ítem muestra un icono de papelera de 24px al pasar el ratón o al enfocarlo. Al pulsarlo, la
  fila se sustituye por una confirmación en línea («¿Eliminar «título»?» con iconos de gancho y
  aspa, sin modal). El borrado es lógico: oculta el chat y su historial del listado sin eliminarlos.
- No hay un enlace de navegación separado para Chat, proyectos, modelos ni agentes. Las sesiones
  cambian desde el historial y los agentes se administran desde Configuración.
- **Configuración** fijo al pie.

### 5.2 Cabecera

Grid `1fr auto 1fr`, 56px, borde inferior. Izquierda: título de la página en 13px `--muted`.
Centro: selector segmentado del proyecto de la conversación (dos botones separados por un borde de
1px). Un chat nuevo muestra **Sin proyecto**; asociar un proyecto lo asigna a esa sesión. El
desplegable lista los workspaces y permite crear uno desde cualquier carpeta del sistema en un
modal independiente. Derecha: botón **Contexto** de 36px, radio 4px; con `aria-expanded="true"` se
pinta en `--accent`.

### 5.3 Mensajes

- **Asistente:** sin caja, texto `#dce5e8` directo sobre `--bg`. Avatar 30px con `✦`.
- **Usuario:** `row-reverse`, burbuja a la derecha, máximo 560px, radio 14px, fondo `--user`. Es el
  único elemento con borde muy redondeado.
- Metadatos 11px `--muted`. Copiar: 30px, oculto hasta hover/focus del mensaje.
- **Scroll:** la lista sigue el contenido nuevo solo mientras el usuario está abajo (umbral 64px).
  Subir durante el streaming no obliga a volver; al llegar al fondo se reanuda el seguimiento.

#### Markdown obligatorio

Toda respuesta del asistente se renderiza como Markdown, para que los modelos muestren su respuesta
con la estructura que corresponde:

- Títulos `h1–h6`, negritas, cursivas, tachado, listas ordenadas y no ordenadas.
- Enlaces, citas, separadores y tablas.
- Código inline y bloques de código con scroll horizontal.

Reglas:

| Elemento | Estilo |
|---|---|
| `pre` | Fondo `--pre-bg`, texto `--pre-text`, radio 4px, padding 8–10px, scroll horizontal |
| `code` inline | Mono `.9em`, fondo `--code-bg`, texto `--code-text`, radio 4px |
| `blockquote` | Borde izquierdo de 3px `--accent-strong`, texto `--muted` |
| Tablas | `border-collapse`, celdas con `--line`, `th` en `--surface-hover` |
| `a` | `--accent`, abre en el navegador del sistema con `rel="noopener noreferrer"` |

- HTML crudo deshabilitado: nunca `dangerouslySetInnerHTML`.
- El código se muestra, no se ejecuta.
- Librería propuesta: `react-markdown` + `remark-gfm`.

#### Pensando (thinking)

Arriba de la burbuja del asistente, una fila con la etiqueta **Pensando** a la izquierda y una
flecha `▶` a la derecha. Toda la fila es el botón; no hay flecha suelta.

- Colapsado: `Pensando ▶`, 12px `--muted`.
- Al hacer clic: la flecha pasa a `▼` y se abre **dentro de la burbuja** un cuadro con el
  razonamiento del modelo.
- Al volver a hacer clic se cierra y la flecha regresa a `▶`. Es un interruptor de dos estados.
- El cuadro usa una tipografía más técnica: mono 12px, fondo `--thinking-bg`, borde `--line`,
  radio 4px, máximo 15em con scroll propio.
- Las llamadas a herramientas aparecen dentro del mismo cuadro, intercaladas con el razonamiento en
  el orden real: el texto que el modelo pensó, después la herramienta y luego el razonamiento que
  siguió. Cada llamada es una tarjeta más oscura (`--bg`, borde `--line`, radio 4px) con un icono de
  herramienta antes del nombre en `--text` y la fuente mono 11px; mientras se ejecuta muestra un
  cuadrado animado de 2.5px que desaparece cuando la herramienta responde. El cuadro se abre mientras
  la respuesta está en streaming.
- Mientras el modelo piensa y todavía no hay texto: **tres burbujas de chat animadas** dentro de la
  burbuja, con retardos escalonados. No se usan puntos sueltos ni spinner.
- `aria-expanded` en la fila y `aria-controls` al cuadro. `Esc` no lo cierra; solo el clic.

### 5.4 Composer

Máximo 900px, radio 8px, `--surface`, sombra suave. Al enfocar: borde menta
`rgba(141,225,208,.48)` y anillo `0 0 0 3px rgba(141,225,208,.06)`.

Dos filas dentro de la misma caja:

```
┌──────────────────────────────────────────────────────────────┐
│ Escribe tu mensaje…                                          │
├──────────────────────────────────────────────────────────────┤
│ Luna-Latest ▼  │  Plan ▼                  23k (8%)   [➤]   │
└──────────────────────────────────────────────────────────────┘
```

- **Fila superior:** textarea sin borde, una línea inicial (32px), ampliable hasta 200px,
  placeholder `#687482`.
- **Fila inferior:** selectores de modelo y agente principal a la izquierda, uso de contexto a la
  derecha y botón enviar al final.
- **Selector de modelo:** sin caja, sin borde y sin fondo; solo texto 12px y chevron de 14px. Hover
  sube el texto a `--text`; foco con anillo menta. El menú es `--surface-raised`, radio 4px, ítems
  de 32px con hover `--surface-hover`; los modelos se agrupan por proveedor y se ordenan por nombre
  dentro de cada grupo. El nombre del proveedor se muestra en blanco, con fondo más oscuro y dos
  puntos al final.
- **Selector de agente:** mismo estilo que el selector de modelo; lista solo agentes principales
  habilitados y empieza con **Plan**. Cambiarlo no crea otro chat ni elimina el historial; solo cambia
  el agente que atenderá el siguiente mensaje.
- **Uso de contexto:** mono 11px con el patrón `23k (8%)`. Color por nivel: bajo
  `--accent-strong`, medio `--warn`, alto `--danger`. Mientras se genera una respuesta conserva el
  último valor conocido en lugar de mostrar `—`.
- **Botón enviar:** 36×36, radio 4px, menta. Mientras ejecuta se convierte en detener.
- **Adjuntar archivos:** botón de clip de 32px a la izquierda de los selectores; abre el selector nativo
  de Windows con selección múltiple (hasta 5 archivos y 20 MB cada uno). La franja de adjuntos va
  encima del textarea, dentro de la misma caja: tarjetas de radio 4px sobre `--surface-raised` con
  miniatura para imágenes (o el clip), nombre truncado, tamaño en mono 10px y `×` para quitarlas antes
  de enviar. Mientras suben se muestra `Subiendo…`. El envío se habilita con texto **o** con adjuntos.
- **Adjuntos enviados:** bajo la burbuja del usuario, alineadas a la derecha, con nombre y tamaño; no
  usan miniatura remota (la imagen viaja al modelo, no al navegador).
- Ningún control usa forma de píldora. Los bordes redondeados amplios quedan reservados a las
  burbujas de chat.

### 5.5 Panel de contexto

264px, borde izquierdo, scroll propio. Secciones en orden fijo:
| Sección | Contenido |
|---|---|
| Proyecto | Nombre, ruta, estado y acciones de icono para abrir la carpeta o gestionar |
| Archivos cambiados | Cambios del chat actual agrupados por archivo, con `+n −n` y **Deshacer** por archivo; clic abre el diff |
| MCP | Listado simple de servidores: punto verde si está conectado, rojo si no |
| Subagentes | Ejecuciones: agente, estado, duración; clic abre el detalle |

Los títulos van en 13px mayúsculas. Cada sección es un acordeón: clic en el título la expande o
colapsa (▶ / ▼). Por defecto **Proyecto** y **Archivos cambiados** están abiertos, y **MCP** y
**Subagentes** cerrados. Las cabeceras muestran el conteo cuando aplica y, si hay subagentes en curso,
un cuadro animado. Cada sección vacía muestra un texto corto en español, nunca un hueco. Agregar una sección =
agregar una entrada a la lista, sin tocar el layout. Las tarjetas de archivo usan radio 4px. Las listas
de **Archivos cambiados**, **MCP** y **Subagentes** tienen altura máxima de 208px (`max-h-52`) con
scroll propio, para que el panel no cambie de tamaño. **Archivos cambiados** solo lista los cambios del
chat abierto y solo documentos: las carpetas creadas o eliminadas no aparecen; sin chat no muestra
ninguno. Sus acciones de icono (retroceder y gancho) deshacen o
mantienen todo el chat: deshacer restaura los archivos y limpia la lista; mantener la vacía y deja los
cambios como base de una sesión nueva. Cada sección lleva un icono muted antes del título y sus
acciones son botones de icono de 26px, con `aria-label` y tooltip en español.

### 5.6 Tarjeta de aprobación

**No es un modal.** Se dibuja encima del composer, mismo ancho, sin backdrop, sin bloquear la
pantalla. Fondo `--surface-raised`, borde `--line`, radio 6px.

- Para comandos: comando en mono, con salto de línea y seleccionable; directorio de trabajo en mono
  11px `--muted`; nota de que la aprobación aplica solo a ese comando exacto.
- Para eliminar archivos: muestra la ruta seleccionable.
- Para cambios de agentes: indica si se crea, actualiza o elimina y muestra el agente afectado.
  Para crear o actualizar, un botón **Detalles** abre el formulario de configuración del agente
  (`AgentConfigForm`) editable: nombre, descripción, especialidad, prompt, permisos por herramienta y
  estado; por defecto la tarjeta se mantiene compacta. En una actualización se carga el agente actual
  y se superponen los cambios propuestos. La aprobación envía la configuración editada; denegar no
  envía configuración. Para eliminar solo se muestra el nombre, sin formulario.
- **Aprobar** primario menta; **Denegar** fantasma con hover `--danger`.
- Al resolver desaparece y un toast confirma el resultado.

### 5.7 Modal de configuración

`<dialog>` nativo, tamaño fijo **760×560**, radio 10px, backdrop `rgba(3,6,9,.75)` con blur.
Dos paneles internos:

- Nav izquierda de 178px con los nombres de cada configuración; ítems de 32px con radio 4px.
- Panel derecho con los configurables de la sección elegida, con scroll propio.
- Sección activa: fondo `rgba(141,225,208,.09)`, borde `.22`, texto `--accent`.
- Las secciones son datos. Agregar una es agregar una entrada; no cambia el layout.

Secciones actuales:

| Sección | Configurables |
|---|---|
| General | Tema (oscuro, fijo), idioma (español, fijo) |
| Workspaces | Abrir en un chat nuevo, reconexión, apertura en el explorador y eliminación del registro; el alta se hace desde el selector de proyecto de la cabecera |
| Agentes | Listado de subagentes, edición de su prompt y permisos, y alta desde una descripción con propuesta editable |
| Modelos y proveedores | Acordeones para OpenCode Zen y NVIDIA; los conectados listan sus modelos y los pendientes solicitan API key |
| MCP | Servidores MCP: listado, estado de conexión y alta, edición y eliminación |

La selección de modelo por conversación está en el composer, no en Configuración.

En **Modelos y proveedores**, cada proveedor se presenta como un acordeón. Al abrir uno conectado
se muestra su lista de modelos; al abrir uno pendiente se solicita únicamente su API key. El backend
determina la URL del proveedor y conserva la credencial cifrada.

### 5.7.1 Pestaña MCP

La lista muestra el estado real de cada servidor (`connected`, `connecting`, `disabled`, `error`) y,
cuando está conectado, cuántas herramientas expone. Un servidor en `error` muestra el motivo en una
línea bajo su nombre.

- Cada fila: punto de estado, nombre, tipo (`local` o `remote`), estado de conexión, número de
  herramientas y el motivo cuando hay error.
- Una sola acción primaria, **Conectar**, abre el alta. El detalle del servidor seleccionado muestra
  sus herramientas, los nombres de las cabeceras configuradas en un remoto y las acciones de icono
  **Editar** y **Eliminar**; el borrado se confirma en línea.
- Formulario: dos pestañas, **Estándar** y **Avanzado**. Al guardar se usa la pestaña activa y
  cambiar de pestaña no pierde lo escrito en la otra. El nombre y las acciones quedan siempre
  visibles; al editar, el nombre no cambia.
- **Estándar**: tipo **Local (stdio)** o **Remoto (HTTP)**; local pide **Comando** (se separa por
  espacios) y directorio de trabajo opcional; remoto pide **URL** y una lista de cabeceras con
  nombre y valor, un botón **+** (`aria-label` «Añadir cabecera») para agregar filas y un icono para
  quitar cada una. Las filas con ambos campos vacíos se ignoran; una fila a medias, un nombre vacío
  o duplicado (sin distinguir mayúsculas) muestra un error en español.
- El valor de la cabecera es el valor **real** (por ejemplo, `Bearer sk-...`). El archivo
  `config.json` es local y está en `.gitignore`, así que los secretos se guardan directamente ahí.
  Para compatibilidad, también se admiten referencias `{env:NOMBRE}`.
- **Avanzado**: un área de texto con la definición completa en JSON (`type`, `command`/`url`, `cwd`,
  `environment`/`headers`, `disabled`, `timeout`; nunca `status`, `error` ni `tools`). Al entrar
  desde Estándar con el texto vacío se rellena con los campos estándar si son válidos; un texto
  existente no se sobrescribe. Ayuda: «El JSON contiene la definición completa del servidor. Al
  guardar se usa la pestaña activa.»
- **Conectar**, junto a Guardar y Cancelar, valida la pestaña activa y prueba la conexión sin
  guardar. El resultado aparece en línea (`role="status"`): «Conectando…», «Conexión correcta: N
  herramienta(s)» o el error del backend en color de peligro. No usa modal.
- El estado se actualiza al abrir la pestaña y después de cada alta, edición o eliminación.
- Para activar o desactivar un servidor se edita `disabled` en **Avanzado**.
- Las acciones se ejecutan contra la API del backend; la interfaz nunca edita el archivo de
  configuración. El formato de MCP está en [`backend/docs/mcp.md`](../../backend/docs/mcp.md).

### 5.7.2 Pestaña Agentes

La sección **Agentes** administra los subagentes (`agent_type` = `specialized`). Los agentes
principales no se editan aquí.

- **Listado:** una fila por subagente con nombre, especialidad y descripción; a la derecha, estado
  habilitado/deshabilitado. Al hacer clic en una fila se abre el editor.
- **Crear agente:** primero se pide una descripción en español. **Generar propuesta** usa el modelo
  elegido en el chat (o el primero disponible) y devuelve una configuración que aún no se guarda.
  Después se muestra el mismo formulario, editable, y **Crear agente** la persiste. **Volver** regresa
  al listado sin guardar.
- **Editor:** carga el agente con su prompt y permite guardar cambios. El formulario compartido
  (`AgentConfigForm`) incluye nombre, descripción, especialidad, prompt en un área mono alta y
  permisos presentados como acciones en lenguaje natural (**Leer archivos**, **Ejecutar comandos**),
  nunca como identificadores internos de herramienta.
- El prompt indica que el system prompt se guarda en inglés; la propuesta escribe nombre, descripción
  y especialidad en español y tampoco menciona identificadores de herramientas. Los presets de
  permisos son **Solo lectura**, **Lectura y escritura** y **Escritura + comandos**; cuando la
  selección no coincide con ninguno se muestra **Personalizado**.
- Solo se listan las acciones disponibles para subagentes (`available_to_subagents`). Las que
  requieren aprobación se marcan con una nota.
- **¿Puede usar MCP?:** bajo los permisos, una única casilla. Marcada, el agente usa todos los
  servidores MCP conectados; sin marcar, no recibe ninguna herramienta MCP.
- Estados de carga, error y vacío en español. El listado se actualiza al volver de una edición o alta.

`Esc` cierra y el foco vuelve al elemento que lo abrió.

### 5.8 Modal de diff

480px de ancho, altura fija de 460px con scroll interno, radio 10px: nombre del archivo en cabecera y
diff unificado en mono 10.5px. `+` en `--diff-add`, `-` en `--diff-del`, contexto `--diff-ctx`,
cabeceras `--diff-head`. La cabecera incluye un botón de icono (retroceder) para restaurar el archivo a
su estado previo a los cambios del chat.

### 5.8.1 Modal de subagente

560px de ancho y altura fija de 520px, con scroll propio en el cuerpo. Cabecera con agente y estado.
El cuerpo se ve como el chat: un acordeón **Tarea** y un bloque **Pensando** con el razonamiento y,
intercaladas en el orden real, las llamadas a herramientas. Cada herramienta es una tarjeta más oscura
con icono, nombre, estado y un cuadrado animado mientras se ejecuta; al hacer clic en el nombre se
despliega debajo un panel pequeño con argumentos y resultado, sin tapar el razonamiento. Fuera del
bloque de pensamiento se muestra la respuesta en Markdown (o el error en texto plano). **Tarea** y
**Pensando** abren por defecto. Mientras la ejecución sigue en curso se actualiza cada 2s y muestra el
cuadro animado. El cuerpo sigue el contenido nuevo solo si el usuario está al fondo, igual que el chat.
`Esc` o el botón **Volver al chat** lo cierran sin abandonar la conversación.

### 5.8.2 Modal de documentos

`<dialog>` nativo de hasta 680px de ancho y 80vh de alto, radio 10px, cabecera fija y lista con
scroll propio. Muestra miniatura para imágenes y icono por extensión (PDF, Word, hoja, código o
archivo genérico) para el resto, con nombre, tamaño y fecha. Cada fila permite adjuntar a un chat
o a un chat nuevo (selector en línea con scroll que incluye **Nuevo chat**), eliminar con
confirmación y, en la cabecera, **Eliminar todos**. Los estados y errores se muestran en español; no hay errores crudos.

### 5.9 Toasts, menú y avisos

Toast abajo a la derecha, `--surface-raised`, radio 6px, sombra suave; error en `#4b252b` /
`#ffd9d9`. Menú contextual de 140px mínimo, radio 6px, ítems de 32px con radio 4px. Los avisos usan
los tokens de advertencia, nunca rojo.

---

## 6. Mockups objetivo

### 6.1 Chat con panel de contexto

```
┌────────────────┬───────────────────────────────────────────┬─────────────────┐
│ ✦ SzAI      ⊟  │ Chat       [ Sin proyecto ▾ ]      (Ctx) │ CONTEXTO        │
│                ├───────────────────────────────────────────┤ Proyecto        │
│ + Nuevo chat   │  ✦  Respuesta en Markdown, sin caja       │ ┌─────────────┐ │
│                │     • lista  **negrita**  `código`        │ │ SzClient    │ │
│ Conversación 1 │                                          │ │ C:\...\Sz   │ │
│ ● Conversación │ ┌───────────────────────────────────────┐ │ └─────────────┘ │
│ Conversación 2 │ │ Pensando ▶                            │ │ Archivos (2)    │
│ Conversación 3 │ │ al abrir: ▼ + caja mono del thinking  │ │ ┌─────────────┐ │
│                │ └───────────────────────────────────────┘ │ │ api.ts +12  │ │
│                │               ┌─────────────────────────┐ │ └─────────────┘ │
│                │               │ Mensaje del usuario     │ │ MCP             │
│                │               └─────────────────────────┘ │ ● ollama        │
│                │ ┌ Aprobar comando ──────────────────────┐ │ ○ filesystem    │
│                │ │ npm run build                         │ │ Subagentes      │
│                │ │ en el workspace   [Denegar] [Aprobar] │ │                 │
│                │ └───────────────────────────────────────┘ │                 │
│                │ ┌───────────────────────────────────────┐ │                 │
│                │ │ Escribe tu mensaje…                   │ │                 │
│                │ ├───────────────────────────────────────┤ │                 │
│ ⚙ Configuración│ │ Luna-Latest ▼ │ Plan ▼  23k (8%) [➤] │ │                 │
│                │ └───────────────────────────────────────┘ │                 │
└────────────────┴───────────────────────────────────────────┴─────────────────┘
```

Mientras el modelo piensa sin texto todavía, la fila de contenido muestra tres burbujas animadas en
lugar de las palabras.

### 6.2 Chat nuevo sin proyecto

```
┌────────────────┬───────────────────────────────────────────┬─────────────────┐
│ ✦ SzAI      ⊟  │ Chat       [ Sin proyecto ▾ ]      (Ctx) │ CONTEXTO        │
│                ├───────────────────────────────────────────┤ Proyecto        │
│ + Nuevo chat   │                                           │ Esta conversación│
│ Historial      │          ¿En qué puedo ayudarte?          │ aún no tiene un │
│ Conversación 1 │                                           │ proyecto asignado│
│ Conversación 2 │ ┌───────────────────────────────────────┐ │                 │
│ Conversación 3 │ │ Escribe tu mensaje…                   │ │                 │
│                │ ├───────────────────────────────────────┤ │                 │
│                │ │ Seleccionar modelo          — (—) [➤] │ │                 │
│ ⚙ Configuración│ └───────────────────────────────────────┘ │                 │
└────────────────┴───────────────────────────────────────────┴─────────────────┘
```

### 6.3 Modal de configuración

```
┌──────────────────────────────────────────────────────────────┐
│ CONFIGURACIÓN                                         [ ✕ ]  │
│ Ajustes de SzClient                                          │
├───────────────┬──────────────────────────────────────────────┤
│ General       │ Tema                                         │
│ Agentes       │                                              │
│ Modelos y prov│  La selección de modelo está en el chat      │
│ MCP           │                                              │
│               │ Idioma                                       │
│               │  Español (fijo)                              │
└───────────────┴──────────────────────────────────────────────┘
```

### 6.4 Modal de diff

```
┌──────────────────────────────────────────────────┐
│ src/features/chat/ChatView.tsx            [ ✕ ]  │
├──────────────────────────────────────────────────┤
│ @@ -24,7 +24,9 @@                                │
│  async function send(text: string) {             │
│ -    return post("/chats", text)                 │
│ +    const res = await post("/chats", text)      │
│ +    return res                                  │
└──────────────────────────────────────────────────┘
```

### 6.5 Estado vacío

```
                 ✦

        Comienza una conversación

   Escribe un mensaje o asocia un proyecto
   a esta conversación.
```

---

## 7. Estados y feedback

| Estado | Regla |
|---|---|
| Cargando / pensando | Tres burbujas de chat animadas, nunca spinner ni skeleton. El razonamiento llega por el evento `thinking` |
| Texto en streaming | Llega por el evento `token` y se renderiza como Markdown |
| Vacío | Mensaje corto en español + acción sugerida |
| Error | Texto del backend en español, en toast o dentro del bloque afectado |
| Ejecutando | Botón enviar cambia a detener; el panel de contexto actualiza subagentes |
| Aprobación pendiente | Tarjeta sobre el composer; el envío sigue disponible |

---

## 8. Accesibilidad y teclado

- Botones de solo icono: `aria-label` + `title`.
- Estados de despliegue: `aria-expanded`. Mensajes dinámicos: `role="status"` / `aria-live`.
- Foco visible siempre: borde menta más anillo suave. Nunca `outline: none` sin sustituto.
- Teclado: `Esc` cierra diálogos, `Enter` envía, `Shift+Enter` salto de línea.
- `[hidden] { display: none !important; }` global.
- Iconos SVG inline, trazo `currentColor`, `aria-hidden="true"`, estilo Lucide/Feather.

---

## 9. Movimiento

- Mensajes nuevos y estado vacío: `aparece` (opacidad + 8px), .28s / .45s.
- Hover: fondo, borde y color .2s. Flecha de Pensando .15s. Panel de contexto .18s.
- Burbujas de carga: `burbuja` (subida de 3px + opacidad), 1s, retardos .15s y .3s en la segunda y
  tercera.
- Sin animaciones de carga con giro.

---

## 10. Pendientes

- Campos exactos de **Modelos y proveedores** y **MCP**.
- Definir si el panel de contexto recuerda su estado entre sesiones.
