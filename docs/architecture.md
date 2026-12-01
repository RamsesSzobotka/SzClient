# Arquitectura del Proyecto SzClient

## Resumen General

Este documento describe la arquitectura del proyecto SzClient. El backend usa **Python**; el frontend **React**
---

## Estructura Raíz del Proyecto

```
SzClient/
├── backend/                # Backend (Python)
│   ├── Main.py             # Punto de entrada de la aplicación
│   ├── pyproject.toml      # Dependencias y configuración de herramientas (uv)
│   ├── tests/              # Tests del backend (pytest)
│   ├── providers/          # Proveedores externos (ver README en providers/)
│   ├── core/               # Núcleo central del backend
│   │   ├── config/         # Configuraciones del backend (no sensibles)
│   │   │   ├── agents/     # Configuración de agentes
│   │   │   │   ├── mainAgents/ # Prompts de agentes principales (.md)
│   │   │   │   └── subAgents/  # Prompts de sub-agentes (.md)
│   │   │   └── config.json # Configuración pública: accesos a tools, MCPs, proveedores, etc.
│   │   ├── db/             # SQLAlchemy, sesiones, migraciones y almacenamiento local
│   │   │   ├── base.py
│   │   │   ├── database.py
│   │   │   ├── models.py
│   │   │   ├── migrations/ # Migraciones de base de datos
│   │   │   └── storage/    # Almacenamiento (SQLite, Chroma, etc.)
│   │   └── security/       # Autenticación, cifrado y autorización
│   │       └── encryption.py
│   │
│   ├── utils/              # Funciones reutilizables/helpers
│   │   ├── formatters/     # Formateo de texto, fechas, etc.
│   │   └── helpers/        # Funciones auxiliares generales
│   │
│   ├── routes/             # Definición de rutas HTTP
│   │   └── *.py            # Archivos de rutas por recurso
│   │
│   ├── controllers/        # Comunicación con services + formateo respuestas HTTP
│   │   └── *.py            # Un controller por recurso/funcionalidad
│   │
│   └── services/           # Lógica de negocio
│       └── *.py            # Services que conectan a DB o a providers/otros services
│
├── frontend/               # Frontend (React + TypeScript + Tailwind)
│   ├── src/
│   │   ├── api/            # Cliente HTTP y un módulo por recurso del backend
│   │   ├── features/       # Dominios: chat, agents, workspaces, models
│   │   ├── components/     # UI genérica reutilizable
│   │   ├── layouts/        # Estructura visual compartida (AppShell)
│   │   ├── hooks/          # Hooks compartidos entre features
│   │   ├── lib/            # Utilidades puras y configuración (config.ts)
│   │   ├── types/          # Tipos generados desde el OpenAPI del backend
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── public/             # Assets estáticos
│   ├── docs/               # Documentación exclusiva del frontend
│   └── package.json
│
└── docs/                   # Documentación del proyecto
    ├── architecture.md     # Este archivo
    └── Ai-Development-log.md  # Registro de cambios realizados por IA
```

Las carpetas que aún no existen se implementarán respetando esta estructura. `backend/` es la raíz
del paquete Python: no se usa una carpeta `src/` intermedia porque el backend se ejecuta como
aplicación propia desde `Main.py`, no como paquete distribuible.

---

## Responsabilidades por Capa

### Core (`core/`)

| Carpeta | Responsabilidad |
|---------|-----------------|
| `config/` | Configuraciones públicas y sensibles del backend. `config.json` contiene accesos públicos de agentes, proveedores, MCP y exclusiones de indexación. Pydantic Settings carga `.env`, crea los directorios locales y resuelve sustituciones `{env:NOMBRE}` sin guardar secretos en el JSON público. |
| `config/agents/mainAgents/` | Prompts en Markdown de los agentes principales. |
| `config/agents/subAgents/` | Prompts en Markdown de los sub-agentes (usados por agentes principales). |
| `db/` | Modelos SQLAlchemy, sesiones, migraciones Alembic y almacenamiento local (SQLite, Chroma). |
| `security/` | Autenticación por cookie de sesión revocable (token aleatorio con hash persistido), encriptación y autorización/verificación de accesos. |

### Providers (`providers/`)

Ver `providers/README.MD` para detalles. Contiene integraciones con servicios externos.
No ejecuta lógica de negocio ni accede a la base de datos.

### Utils (`utils/`)

Funciones puras reutilizables: formateo, validación, helpers genéricos. Sin lógica de negocio.

### Routes (`routes/`)

**Solo** definen rutas HTTP. Delegan a controllers. No contienen lógica de negocio.

### Controllers (`controllers/`)

- Reciben request de routes
- Llaman a services
- Formatean respuesta HTTP con código de estado apropiado
- No contienen lógica de negocio compleja

### Services (`services/`)

**Lógica de negocio real.** Dos tipos:
- **DB Services**: Conectan directamente a `core/db/`
- **Provider Services**: Conectan a `providers/` u otros services

### Frontend (`frontend/`)

Capa visual. Solo consume la API HTTP del backend; no accede a base de datos, proveedores ni
APIs externas, y no contiene lógica de negocio.

| Carpeta | Responsabilidad |
|---------|-----------------|
| `src/api/` | Cliente HTTP único (`client.ts`) y un módulo por recurso: `agents.ts`, `workspaces.ts`, `models.ts`, `chat.ts`. |
| `src/features/` | Una carpeta por dominio (`chat/`, `agents/`, `workspaces/`, `models/`). Cada feature agrupa sus componentes, su consumo de API y sus tipos locales. |
| `src/components/` | UI genérica y reutilizable (botones, modales, estados vacíos). Sin llamadas a la API. |
| `src/layouts/` | Estructura visual compartida entre pantallas (`AppShell`: navegación + área de contenido). |
| `src/hooks/` | Hooks reutilizables entre features (aprobaciones, streaming). |
| `src/lib/` | Funciones puras y configuración. `config.ts` es el **único** archivo que lee variables de entorno; el resto importa `config`. |
| `src/types/` | Tipos generados desde `/openapi.json` del backend. No se editan a mano. |

**Stack del frontend:** Vite, React, TypeScript, Tailwind CSS, React Router (rutas `/chat`,
`/workspaces`, `/agents`, `/models`, `/settings`), TanStack Query para estado de servidor y
Zustand solo si aparece estado global compartido. Tipos generados con `openapi-typescript`.

**Aislamiento entre features:** una feature nunca importa de otra feature; lo compartido sube a
`components/`, `hooks/` o `lib/`.

---

## Flujo de Request

```
Request → Routes → Controllers → Services → (DB / Providers / Otros Services)
                                    ↓
                              Response ← Controllers ← Routes
```

---

## Flujo del Frontend

```
Usuario → Feature (componente) → Hook / TanStack Query → src/api/<recurso>.ts
                                                              ↓
                                            src/api/client.ts → API HTTP del backend
```

1. La ruta (`App.tsx` / React Router) monta la feature correspondiente dentro del `AppShell`.
2. El componente renderiza estado y dispara acciones; no llama a `fetch` directamente.
3. Los hooks de TanStack Query envuelven cada módulo de `src/api/`.
4. `client.ts` centraliza la URL base (`VITE_API_URL`), los headers y la normalización de errores.
5. Los tipos de request/response vienen de `src/types/` (generados del OpenAPI).

---

## Streaming (SSE)

El chat y las ejecuciones de agentes se transmiten con **Server-Sent Events** (`text/event-stream`).
La petición es un `POST` con cuerpo (chat, modelo, workspace), por lo que el cliente consume el
stream con `fetch` + `ReadableStream` leyendo los frames `event:`/`data:`.
El endpoint de chat es `POST /chats/{chat_id}/messages/stream`; requiere la sesión del usuario y
persiste el mensaje del usuario junto con la respuesta parcial o completa del asistente.

Tipos de evento (contrato backend ↔ frontend):

| Evento | Contenido | Destino en la interfaz |
|---|---|---|
| `thinking` | Fragmento del razonamiento del modelo | Bloque **Pensando** dentro de la burbuja |
| `token` | Fragmento de texto de la respuesta | Burbuja del asistente (Markdown) |
| `tool` | Herramienta invocada, argumentos y estado | Panel de contexto (MCP / Subagentes) |
| `aprobacion` | Identificador, comando y directorio | Tarjeta de aprobación sobre el composer |
| `uso` | Tokens usados, `num_ctx` y porcentaje | Indicador de contexto del composer |
| `aviso` | Aviso de la ejecución | Banner o toast |
| `fin` | Identificador del mensaje y resumen de la ejecución | Cierre del stream y persistencia |
| `error` | Mensaje de error | Toast y burbuja de error |

Orden habitual: `thinking` → `token` → `tool`/`aprobacion` → `token` → `uso` → `fin`.

- Cancelación: el cliente aborta la lectura; el backend persiste el turno parcial y lo marca como
  interrumpido.
- Aprobaciones: se resuelven con un `POST` independiente al identificador recibido en `aprobacion`.
  El comando aprobado es el exacto; si cambia, se emite una nueva solicitud.
- Las rutas exactas se fijan en la especificación del backend; este documento define el contrato
  de eventos.

---

## Configuración Centralizada

Toda configuración tiene **un solo punto de lectura**. Ningún archivo lee variables de entorno ni
define URLs por su cuenta: se importa el objeto de configuración del lado correspondiente.

| Dato | Único lugar de definición | Único lugar de lectura |
|---|---|---|
| URL y puerto de la API, secretos | `backend/.env` | `backend/core/config/` |
| Accesos de agentes, tools, MCPs, proveedores | `backend/core/config/config.json` | `backend/core/config/` |
| URL del backend en el cliente | `frontend/.env` (`VITE_API_URL`) | `frontend/src/lib/config.ts` |

Reglas:

1. El valor se cambia en `.env`; el código no se toca.
2. `.env` nunca se versiona. Se versiona `.env.example` con las claves y valores de referencia.
3. En el frontend solo `src/lib/config.ts` usa `import.meta.env`. Ningún otro archivo lee variables
   de entorno ni escribe una URL hardcodeada.
4. Las variables `VITE_*` terminan en el bundle del navegador: nunca contienen secretos. Las
   credenciales de proveedores viven solo en el backend.
5. Si una configuración nueva aplica a ambos lados, se define una clave por lado en su `.env`;
   no se comparte un archivo entre backend y frontend.

```ts
// frontend/src/lib/config.ts — único lector de entorno en el cliente
export const config = {
  apiUrl: import.meta.env.VITE_API_URL,
} as const;
```

```ts
// frontend/src/api/client.ts
import { config } from "../lib/config";

const response = await fetch(`${config.apiUrl}/api/agents`);
```

---

## Persistencia relacional

SQLite es la base relacional principal; SQLAlchemy define los modelos y Alembic administra las
migraciones desde `backend/core/db/migrations/`. La base predeterminada está en
`backend/core/db/storage/szclient.db`, configurable mediante `SQLITE_PATH`.

| Tabla | Propiedad y relaciones |
|---|---|
| `users` | Cuenta de inicio de sesión; almacena `password_hash`, nunca la contraseña en texto plano. |
| `user_sessions` | Sesiones revocables por usuario; almacena únicamente el hash SHA-256 del token, vencimiento y fecha de revocación. |
| `user_settings` | Configuración del cliente por usuario. |
| `providers` | Proveedores externos pertenecen a un usuario; solo Ollama local puede tener propietario nulo y hay como máximo un registro compartido. `api_key_encrypted` contiene el valor cifrado. |
| `workspaces`, `workspace_state` | Recursos compartidos del equipo y su workspace activo; no se asocian a usuarios. |
| `chats` | Pertenece a un usuario; puede conservar el workspace asociado. No fija proveedor ni modelo. |
| `messages` | Historial ordenado por chat; cada respuesta puede guardar proveedor/modelo, `thinking` y estado `interrupted`. Las herramientas se representan en el historial, no en una tabla de ejecuciones. |
| `workspace_changes` | Diff y acción por ruta, workspace y chat opcional. |
| `agents`, `agent_configs` | Agentes y permisos compartidos por el equipo, sin propietario usuario. |
| `authorization_requests` | Comando exacto, directorio y decisión asociados al chat y a la llamada de herramienta. |

El proveedor/modelo se registra por mensaje del asistente para permitir cambiar de modelo dentro de
un chat sin perder mensajes previos como contexto. Las solicitudes de autorización tienen una tabla
propia porque deben poder resolverse de forma independiente, pero no existe una tabla de
ejecuciones: las llamadas y resultados de herramientas quedan en los mensajes.

Las claves de proveedores externos se cifran con Fernet usando `PROVIDER_ENCRYPTION_KEY` de
`backend/.env`; la clave maestra no se guarda en SQLite ni se envía al frontend. No cambiarla sin
volver a cifrar las credenciales existentes. La URL de Ollama se mantiene en la configuración local
del backend.

---

## Convenciones

1. **Separación estricta**: Controllers no acceden a DB directamente; usan services.
2. **Config centralizada**: `core/config/config.json` para accesos de agentes (tools y servidores MCP), con el formato de MCP documentado en `backend/docs/mcp.md`. Un servidor MCP puede definirse a mano en ese archivo o desde la pestaña MCP de la aplicación: ambas vías escriben el mismo JSON.
3. **Prompts en Markdown**: Agents y sub-agents en `.md` dentro de `core/config/agents/`.
4. **Variables sensibles**: Solo en `.env`, nunca en `config.json` ni código.
5. **Services puros**: Sin dependencias de framework HTTP; testables aisladamente.
6. **Frontend sin lógica de negocio**: solo renderiza estado y envía acciones a la API.
7. **Validación en el backend**: las validaciones del cliente son apoyo de UX, nunca autoridad.
8. **Idioma de la interfaz**: todo texto visible para el usuario final en español.
9. **Configuración centralizada**: cada valor se define en su `.env` y se lee desde un único
   módulo (`core/config/` en backend, `src/lib/config.ts` en frontend). Sin URLs ni rutas
   hardcodeadas.

---

## Próximos Pasos

- [x] Definir estructura del frontend
- [x] Crear `core/config/config.json`
- [x] Crear `frontend/.env.example` (`VITE_API_URL`)
- [x] Inicializar el backend (uv + FastAPI + health check)
- [x] Implementar esquema de base de datos inicial
- [ ] Definir providers necesarios
- [x] Inicializar el proyecto frontend (Vite + TypeScript + Tailwind)
