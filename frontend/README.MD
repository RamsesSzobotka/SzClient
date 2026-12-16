# SzClient — Frontend

Interfaz de usuario en React. Es la capa visual: muestra el estado que entrega el backend y envía
las acciones del usuario a su API. No contiene lógica de negocio ni accede a datos directamente.

## Tecnologías

| Área | Tecnología |
|---|---|
| Build | Vite |
| Librería UI | React |
| Lenguaje | TypeScript |
| Estilos | Tailwind CSS |
| Rutas | React Router |
| Estado | Hooks de React (TanStack Query y Zustand quedaron pendientes) |
| Tipos de API | Mantenidos manualmente en `src/types/` |
| Tests | Vitest + Testing Library |
| Streaming | SSE (`text/event-stream`) con eventos `thinking`, `token`, `tool`, `aprobacion`, `uso`, `aviso`, `fin`, `error` |
| Markdown | `react-markdown` + `remark-gfm` (HTML crudo deshabilitado) |

## Estructura

```
src/
├── api/          # client.ts + un módulo por recurso del backend
├── features/     # chat, agents, workspaces, models
├── components/   # UI genérica reutilizable
├── layouts/      # AppShell: navegación + contenido
├── hooks/        # hooks compartidos entre features
├── lib/          # utilidades puras + config.ts (único lector de entorno)
├── types/        # tipos generados desde el OpenAPI
├── App.tsx
└── main.tsx
```

Detalle de responsabilidades en [`docs/architecture.md`](../docs/architecture.md). Una feature no
importa de otra; lo compartido sube a `components/`, `hooks/` o `lib/`.

## Flujo de datos

```
Componente → hook de React → src/api/<recurso>.ts → client.ts → API del backend
```

Los componentes nunca llaman a `fetch` directamente. La URL del backend se configura con
`VITE_API_URL`.

## Configuración

Un solo punto de lectura: `src/lib/config.ts`. Ningún otro archivo usa `import.meta.env` ni escribe
una URL a mano.

```ts
// src/lib/config.ts
export const config = {
  apiUrl: import.meta.env.VITE_API_URL,
} as const;
```

1. Copiar `.env.example` a `.env` y ajustar los valores.
2. `.env` no se versiona; `.env.example` sí.
3. Las variables `VITE_*` quedan visibles en el bundle: nunca poner secretos.


## Navegación

La ruta de trabajo es `/chat`. Las conversaciones aparecen en el historial del sidebar y cada una
puede asociarse a un proyecto desde la cabecera. La configuración se abre en un modal desde el
sidebar; la administración de agentes y proveedores vive dentro de ese modal.

## Reglas

- Única fuente de datos: la API HTTP del backend. Sin base de datos, proveedores ni APIs externas.
- Sin credenciales ni secretos en el cliente.
- Las validaciones del cliente son apoyo de UX; el backend sigue siendo la autoridad.
- Todo texto visible para el usuario final en español.
- Aplicación de escritorio: ventana mínima 1024×700. Sin adaptaciones móviles ni patrones táctiles.
- Tema oscuro único, acento menta. Tokens en `src/index.css` (ver `szclient-ui-ux`).
- Toda llamada asíncrona contempla estado de carga, error y vacío.
- No inventar campos: los tipos salen del OpenAPI del backend.

## Comandos

```bash
npm install     # instalar dependencias
npm run dev     # servidor de desarrollo en http://127.0.0.1:5173
npm run build   # compilar TypeScript y generar el build de producción
npm run preview # servir el build generado
npm run lint    # analizar el código con oxlint
npm test        # ejecutar los tests una vez (Vitest)
npm run test:watch # tests en modo vigilancia
```

Runner y convenciones de tests: [`docs/testing.md`](./docs/testing.md).

## Documentación

- [`docs/PRD.MD`](../docs/PRD.MD) — requisitos del producto.
- [`docs/architecture.md`](../docs/architecture.md) — arquitectura del proyecto.
- [`docs/Ai-Development-log.md`](../docs/Ai-Development-log.md) — registro de cambios de IA.
- `frontend/docs/` — documentación exclusiva del frontend.
  - [`ui-spec.md`](./docs/ui-spec.md) — especificación visual, componentes y mockups objetivo.
  - [`testing.md`](./docs/testing.md) — runner de tests y convenciones.

## Estado

Interfaz completa: shell navegable para `/chat`, conversaciones persistentes con streaming SSE,
Markdown seguro, regeneración y parada de respuestas, adjuntos y gestor de documentos, panel de
contexto con diffs (deshacer/mantener), tarjetas de aprobación, selector de proyecto por chat, y
modal de configuración con General, Agentes, Modelos/proveedores y MCP. Cubierta con 40 tests
(Vitest) y CI con lint, tipos y build. Detalle por issue en [`docs/issues.md`](../docs/issues.md).
