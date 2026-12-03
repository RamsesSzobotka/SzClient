# AI Development Log

Registro de cambios realizados por agentes de IA en este repositorio.

Formato de cada fila: `Acción | Modelo | Razón | Fecha | Commit`.

- `Acción`: verbo + objeto. `Modelo`: modelo que hizo el cambio. `Razón`: motivo del cambio.
- `Fecha`: `YYYY-MM-DD`. `Commit`: enlace al commit con el cambio
  (`https://github.com/RamsesSzobotka/SzClient/commit/<hash>`). Un commit no puede contener su propio
  hash, por lo que la fila se completa en el commit siguiente (o en el mismo PR).
- Una fila por cambio, agregada al final. No se reescriben filas antiguas.
- Los commits identifican si los hizo una persona o un agente (ver `szclient-git-workflow`).

| Acción | Modelo | Razón | Fecha | Commit |
|---|---|---|---|---|
| Excluir secretos, entornos y artefactos del repositorio | MiniMax-M3.1-Flash | Evitar versionar `.env`, entornos virtuales y compilados | 2026-11-30 | [f07a0fa](https://github.com/RamsesSzobotka/SzClient/commit/f07a0fa) |
| Documentar arquitectura, capas, streaming SSE y configuración centralizada | MiniMax-M3.1-Flash | Alinear el documento de arquitectura con la estructura real y las decisiones tomadas | 2026-11-30 | [78e6fd9](https://github.com/RamsesSzobotka/SzClient/commit/78e6fd9) |
| Crear la especificación visual de la interfaz con mockups | MiniMax-M3.1-Flash | Reutilizar el diseño de la versión anterior con reglas propias de SzClient | 2026-11-30 | [be25eee](https://github.com/RamsesSzobotka/SzClient/commit/be25eee) |
| Agregar skills operativas del proyecto por área | MiniMax-M3.1-Flash | Codificar convenciones, backend, frontend, git, testing, documentación y UI/UX | 2026-11-30 | [599170a](https://github.com/RamsesSzobotka/SzClient/commit/599170a) |
| Documentar tecnologías, comandos y flujo de trabajo en los README | MiniMax-M3.1-Flash | Referencia rápida por lado del proyecto y entrada general del repositorio | 2026-11-30 | [0f771ff](https://github.com/RamsesSzobotka/SzClient/commit/0f771ff) |
| Definir el backlog de issues del MVP | MiniMax-M3.1-Flash | Iniciar el flujo issue → rama → commits → PR a main | 2026-11-30 | [c01b446](https://github.com/RamsesSzobotka/SzClient/commit/c01b446) |
| Registrar los entregables del profesor y el plan de entrega | MiniMax-M3.1-Flash | Verificar cobertura de la entrega y tener seguimiento del avance | 2026-11-30 | [e05d939](https://github.com/RamsesSzobotka/SzClient/commit/e05d939) |
| Mover el análisis del proyecto anterior al directorio de documentación | MiniMax-M3.1-Flash | El documento sirve de referencia y no debe quedar en la raíz | 2026-11-30 | [be34a5e](https://github.com/RamsesSzobotka/SzClient/commit/be34a5e) |
| Definir la configuración de servidores MCP en el backend | MiniMax-M3.1-Flash | La guía exige integrar MCP de verdad, con definición manual o desde la aplicación | 2026-11-30 | [8bfbaf2](https://github.com/RamsesSzobotka/SzClient/commit/8bfbaf2) |
| Registrar el enlace de cada commit en el AI Development Log | MiniMax-M3.1-Flash | Requisito de trazabilidad: cada commit queda enlazado desde el log | 2026-11-30 | [32cb122](https://github.com/RamsesSzobotka/SzClient/commit/32cb122) |
| Documentar el outcome y el diagrama de arquitectura de alto nivel | MiniMax-M3.1-Flash | Solicitud del usuario: entregable de Outcome y arquitectura de alto nivel para el profesor | 2026-12-01 | [39cab05](https://github.com/RamsesSzobotka/SzClient/commit/39cab05) |
| Enlazar cada issue del backlog con su issue de GitHub | DeepSeek V4.1 Flash Free | Trazabilidad: cada SZ-xx apunta a su issue real | 2026-12-01 | [0de2380](https://github.com/RamsesSzobotka/SzClient/commit/0de2380) |
| Inicializar backend con uv y endpoint de salud | DeepSeek V4.1 Flash Free | Issue #1 (SZ-01): configuración del entorno de desarrollo | 2026-12-01 | [f96cd01](https://github.com/RamsesSzobotka/SzClient/commit/f96cd01) |
| Inicializar frontend con Vite, React y Tailwind | DeepSeek V4.1 Flash Free | Issue #1 (SZ-01): configuración del entorno de desarrollo | 2026-12-01 | [e2045a6](https://github.com/RamsesSzobotka/SzClient/commit/e2045a6) |
| Dejar de versionar el archivo `.env` del backend | DeepSeek V4.1 Flash Free | Issue #1 (SZ-01): los secretos y entornos no se versionan | 2026-12-01 | [d06eb8e](https://github.com/RamsesSzobotka/SzClient/commit/d06eb8e) |
| Centralizar la configuración del backend | GitHub Copilot | Issue #2 (SZ-02): Pydantic Settings, directorios locales, proveedores y exclusiones públicas | 2026-12-01 | [45f3c63](https://github.com/RamsesSzobotka/SzClient/commit/45f3c63) |
| Conectar Ollama y la configuración pública al `.env` | GitHub Copilot | Corregir que los ajustes de Ollama se lean desde variables locales sin quemar valores en el JSON | 2026-12-01 | [0ac5f6c](https://github.com/RamsesSzobotka/SzClient/commit/0ac5f6c) |
| Crear esquema relacional, migraciones y cifrado de API keys | Copilot SDK | Resolver SZ-03 con propiedad de datos por usuario/equipo | 2026-12-01 | [e44f06b](https://github.com/RamsesSzobotka/SzClient/commit/e44f06b) |
| Implementar sesiones seguras y API de workspaces | Copilot SDK | Resolver SZ-04 con sesiones revocables, workspaces compartidos y validación de rutas | 2026-12-01 | [3ffd3b8](https://github.com/RamsesSzobotka/SzClient/commit/3ffd3b8) |
| Implementar proveedores Ollama y OpenCode Zen | Copilot SDK | Resolver SZ-05 con catálogo local/cloud, streaming normalizado, embeddings y credenciales solo backend | 2026-12-01 | [2b69374](https://github.com/RamsesSzobotka/SzClient/commit/2b69374) |
| Cifrar credenciales cloud por usuario en la tabla providers | Copilot SDK | Mantener las API keys fuera del `.env` y cargar solo las del usuario autenticado | 2026-12-01 | [2b69374](https://github.com/RamsesSzobotka/SzClient/commit/2b69374) |
| Implementar streaming SSE del chat | Copilot SDK | Resolver SZ-06 con eventos ordenados, persistencia del turno y estado de interrupción | 2026-12-01 | [e53187a](https://github.com/RamsesSzobotka/SzClient/commit/e53187a) |
| Implementar CRUD, historial y regeneración de chats | Copilot SDK | Resolver issue #7 de conversaciones persistentes | 2026-12-01 | [9d8e1db](https://github.com/RamsesSzobotka/SzClient/commit/9d8e1db) |
| Implementar herramientas seguras sobre workspaces | Copilot SDK | Resolver issue #8 con operaciones de archivos, búsqueda y registro atómico de diffs | 2026-12-01 | [e4acafd](https://github.com/RamsesSzobotka/SzClient/commit/e4acafd) |
| Implementar comandos con aprobación humana | DeepSeek V4.1 Flash Free | Resolver issue #9 (SZ-09): herramienta `run_command` con solicitud, aprobación exacta y de un solo uso, denegación con motivo e historial en mensajes | 2026-12-02 | [69a14c3](https://github.com/RamsesSzobotka/SzClient/commit/69a14c3) |
| Implementar CRUD de agentes, propuestas en lenguaje natural y aprobación de operaciones | DeepSeek V4.1 Flash Free | Resolver issue #10 (SZ-10): agentes especializados con herramientas validadas, prompts en Markdown y edición reservada a agentes principales | 2026-12-02 | [62161e0](https://github.com/RamsesSzobotka/SzClient/commit/62161e0) |
| Centralizar el catálogo de herramientas y exponer los permisos de los agentes | DeepSeek V4.1 Flash Free | Prompts en inglés sin listas de tools, catálogo único en código y endpoints de solo usuario para ver y cambiar las tools permitidas desde la interfaz | 2026-12-02 | [38be912](https://github.com/RamsesSzobotka/SzClient/commit/38be912) |
| Implementar la orquestación de agentes Plan y Build | Copilot SDK | Resolver issue #11 (SZ-11): ejecuciones persistentes, delegación acotada y despacho de herramientas con permisos y aprobaciones asociados | 2026-12-02 | [3d5f3be](https://github.com/RamsesSzobotka/SzClient/commit/3d5f3be) |
| Implementar definiciones y persistencia de servidores MCP | Copilot SDK | Resolver issue #12 (SZ-12) con validación, API CRUD, modal y pruebas del servidor MCP | 2026-12-02 | [fe3d143](https://github.com/RamsesSzobotka/SzClient/commit/fe3d143) |
| Registrar el servidor MCP de prueba en la configuración | Copilot SDK | Verificar con una sesión autenticada que la API persiste y lista la definición | 2026-12-02 | [5078c7e](https://github.com/RamsesSzobotka/SzClient/commit/5078c7e) |
| Implementar indexación RAG incremental y búsqueda semántica | Copilot SDK | Resolver issue #13 (SZ-13) respetando exclusiones configuradas y habilitando fuentes globales y memoria por modelo | 2026-12-02 | [6c13e9d](https://github.com/RamsesSzobotka/SzClient/commit/6c13e9d) |
| Crear shell navegable y rutas principales del frontend | Copilot SDK | Resolver issue #14 con AppShell, navegación persistente y cliente HTTP tipado | 2026-12-02 | [993adb8](https://github.com/RamsesSzobotka/SzClient/commit/993adb8) |
| Reorganizar la interfaz alrededor del chat y la configuración | Copilot SDK | Alinear el historial, los selectores y la gestión de agentes con el flujo visual solicitado para issue #14 | 2026-12-02 | [cce32fa](https://github.com/RamsesSzobotka/SzClient/commit/cce32fa) |
| Registrar la base del frontend en el log de IA | Copilot SDK | Mantener la trazabilidad del commit que documentó la implementación inicial de issue #14 | 2026-12-02 | [52303cb](https://github.com/RamsesSzobotka/SzClient/commit/52303cb) |
| Registrar la reorganización visual del frontend en el log de IA | Copilot SDK | Completar el registro del commit que alineó la interfaz con el flujo de conversación solicitado | 2026-12-02 | [11a74b9](https://github.com/RamsesSzobotka/SzClient/commit/11a74b9) |
| Ajustar el viewport y la altura inicial del input | Copilot SDK | Eliminar el scroll global y comenzar el composer con una línea, según la solicitud del usuario | 2026-12-02 | [9699d3a](https://github.com/RamsesSzobotka/SzClient/commit/9699d3a) |
| Corregir la regeneración cuando el último mensaje es de herramienta | DeepSeek V4.1 Flash Free | Arreglo de error detectado en auditoría: se ignoraba `role="tool"` al elegir el último mensaje | 2026-12-02 | Pendiente |
| Acumular el uso de tokens por ronda en el chat | DeepSeek V4.1 Flash Free | Arreglo de error detectado en auditoría: el uso se sobrescribía en cada ronda | 2026-12-02 | Pendiente |
| Persistir los mensajes del chat por lotes en SQLite | DeepSeek V4.1 Flash Free | Arreglo de error detectado en auditoría: se hacía un commit por token | 2026-12-02 | Pendiente |
| Mover el polling de aprobaciones a threadpool con timeout | DeepSeek V4.1 Flash Free | Arreglo de error detectado en auditoría: el polling bloqueaba el event loop | 2026-12-02 | Pendiente |
| Aplicar `requires_approval` del catálogo de herramientas | DeepSeek V4.1 Flash Free | Arreglo de error detectado en auditoría: el campo no tenía efecto y el fallo debe ser cerrado | 2026-12-02 | Pendiente |
| Añadir caducidad y consumo atómico a las aprobaciones de comando | DeepSeek V4.1 Flash Free | Arreglo de error detectado en auditoría: la aprobación no caducaba ni se consumía | 2026-12-02 | Pendiente |
| Filtrar los agentes delegables en `list_agents` | DeepSeek V4.1 Flash Free | Arreglo de error detectado en auditoría: se devolvían agentes no delegables | 2026-12-02 | Pendiente |
| Cachear las exclusiones de archivos por mtime | DeepSeek V4.1 Flash Free | Arreglo de error detectado en auditoría: se releían en cada operación del workspace | 2026-12-02 | Pendiente |
| Recorrer la indexación de forma async hasta la ruta | DeepSeek V4.1 Flash Free | Arreglo de error detectado en auditoría: `asyncio.run()` dentro de un servicio | 2026-12-02 | Pendiente |
| Eliminar el servidor MCP de prueba de `config.json` | DeepSeek V4.1 Flash Free | Arreglo de error detectado en auditoría: había configuración de test versionada | 2026-12-02 | Pendiente |
| Cablear login, registro y logout del frontend | DeepSeek V4.1 Flash Free | Arreglo de error detectado en auditoría: el frontend no podía autenticarse | 2026-12-02 | Pendiente |
| Sustituir los datos falsos del frontend por un estado vacío | DeepSeek V4.1 Flash Free | Arreglo de error detectado en auditoría: la interfaz mostraba datos inventados | 2026-12-02 | Pendiente |
| Añadir autorización explícita para eliminar archivos | DeepSeek V4.1 Flash Free | Cambio de dirección: solo el borrado requiere aprobación, decidido por el usuario | 2026-12-02 | Pendiente |
| Recortar el alcance de RAG a una herramienta de búsqueda semántica | DeepSeek V4.1 Flash Free | Cambio de dirección: se descartan las colecciones de memoria global y por modelo | 2026-12-02 | Pendiente |
| Dejar pendiente el generador de tipos del frontend | DeepSeek V4.1 Flash Free | Cambio de dirección: no se genera desde `openapi.json` por ahora | 2026-12-02 | Pendiente |
| Documentar la revisión del código de SZ-01..SZ-14 | DeepSeek V4.1 Flash Free | Registro de hallazgos, correcciones y cambios de dirección de la rama `fix/revision-copilot` | 2026-12-02 | Pendiente |
| Corregir la regeneración y el presupuesto del historial | Copilot SDK | No reenviar mensajes posteriores a la respuesta regenerada ni exceder el límite de contexto o romper parejas de herramientas | 2026-12-03 | Pendiente |
| Alinear el host de la API con el origen local del frontend | Copilot SDK | Permitir que la cookie `SameSite=Lax` funcione con credenciales entre los puertos 5173 y 8000 | 2026-12-03 | Pendiente |
| Limitar la búsqueda RAG al workspace y propagar errores inesperados | Copilot SDK | Aplicar el alcance acordado y evitar ocultar fallos de la integración semántica | 2026-12-03 | Pendiente |
