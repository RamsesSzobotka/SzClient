# Revisión del código de SZ-01..SZ-14

## Contexto

Una auditoría del código entregado en los PR #25-#39 (issues SZ-01..SZ-14) encontró errores de
integración que las pruebas no cubrían: piezas que funcionan por separado pero no encajan entre
sí. Las correcciones se aplican en la rama `fix/revision-copilot`. El estado de cada issue sigue
en [issues.md](issues.md); este documento registra los hallazgos y qué cambia en cada uno.

## Hallazgos y correcciones

| # | Hallazgo | Área | Issue | Estado | Qué cambia |
|---|---|---|---|---|---|
| 1 | Regenerar falla tras usar herramientas | Chat | SZ-07 / SZ-11 | Hecho | Ignorar mensajes `tool` al validar la última respuesta y regenerar solo con el historial anterior a ella |
| 2 | El frontend no puede autenticarse | Frontend | SZ-14 | Hecho | Login/registro, guard de sesión, logout y URL API alineada con el host IPv4 de Vite |
| 3 | Historial enviado completo sin recorte | Chat | SZ-07 | Hecho | Presupuesto de caracteres incluyendo metadatos; llamadas y respuestas `tool` se conservan juntas |
| 4 | Uso de tokens sobrescrito por ronda | Chat | SZ-11 | Hecho | Acumular contadores de uso entre rondas |
| 5 | Servidor MCP de test en la configuración versionada | MCP | SZ-12 | Hecho | Eliminar el bloque `szclient-test` |
| 6 | `requires_approval` del catálogo sin efecto | Herramientas | SZ-10 / SZ-11 | Hecho | Respetar la aprobación del catálogo y fallar cerrado si falta un manejador |
| 7 | Aprobación de comando sin caducidad ni consumo | Comandos | SZ-11 | Hecho | Caducidad configurable y consumo atómico de un solo uso |
| 8 | Polling de aprobación bloquea el event loop | Chat | SZ-11 | Hecho | Consultar en threadpool con timeout |
| 9 | `list_agents` devuelve agentes no delegables | Agentes | SZ-10 | Hecho | Filtrar a agentes `specialized` habilitados |
| 10 | Commit por token en SQLite | Chat | SZ-07 / SZ-11 | Hecho | Persistencia por lotes, conservando el estado final |
| 11 | RAG sin conexión al chat ni a los agentes | RAG | SZ-13 | Hecho | `search_documents` para ejecuciones de agentes con permiso, sobre el índice del workspace y sin colecciones globales/de memoria |
| 12 | `asyncio.run()` dentro de un servicio | Indexación | SZ-13 | Hecho | Recorrido async hasta la ruta |
| 13 | Documentación desactualizada (`issues.md`, `architecture.md`) | Docs | — | Hecho | Alinear estados, alcance de RAG y contrato de aprobaciones |
| 14 | Exclusiones de archivos releídas por operación | Workspace | SZ-06 | Hecho | Caché invalidada por `mtime` |
| 15 | Datos falsos y tipos manuales en el frontend | Frontend | SZ-14 | Hecho | Estado vacío honesto; el generador de tipos queda pendiente y documentado |

`Hecho` significa que la corrección está implementada y verificada. La suite completa de backend
terminó con 110 pruebas aprobadas y 1 omitida; el frontend compiló y se verificaron registro,
persistencia de sesión, login y logout desde el navegador.

## Cambios de dirección

Tres decisiones tomadas durante la revisión se apartan de lo que proponía la auditoría o del
alcance original de los issues.

### Permisos de archivos

La auditoría propuso que las escrituras del agente pidieran aprobación. Dirección final: **solo
la eliminación de archivos requiere autorización explícita**; escribir, crear y mover sigue sin
aprobación. Motivo: decisión del usuario. El borrado es irreversible y el diff del historial no
basta para revisarlo antes de que ocurra.

### Alcance de RAG

En lugar de indexar memoria global y por modelo (alcance original de SZ-13), se conectará el
índice existente mediante una herramienta de búsqueda semántica. Las colecciones `memory_*` y
`global_*` quedan fuera y el recorte se documentará junto con el cambio.

### Tipos del frontend

No se construye ahora el generador de tipos desde `openapi.json`. Queda anotado como pendiente en
`src/types/` y los tipos se mantienen a mano mientras tanto.

## Riesgos abiertos y pendientes

- El generador de tipos desde `openapi.json` sigue pendiente por decisión de alcance; los tipos se
  mantienen manualmente en `src/types/`.
- Esta revisión está propuesta en el PR #40 hacia `dev`; `main` no se modifica hasta su integración.
