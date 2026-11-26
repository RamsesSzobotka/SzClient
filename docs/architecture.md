# Arquitectura del Proyecto SzClient

## Resumen General

Este documento describe la arquitectura del proyecto SzClient. El backend usa **Python**; el frontend **React**
---

## Estructura Raíz del Proyecto

```
SzClient/
├── backend/                # Backend (Python)
│   └── src/
│       ├── core/                    # Núcleo central del backend
│       │   ├── config/             # Configuraciones del backend (no sensibles)
│       │   │   ├── agents/         # Configuración de agentes
│       │   │   │   ├── mainAgents/ # Prompts de agentes principales (.md)
│       │   │   │   └── subAgents/  # Prompts de sub-agentes (.md)
│       │   │   └── config.json     # Configuración pública: accesos a tools, MCPs, proveedores, etc.
│       │   ├── db/                 # Todo lo relacionado a base de datos
│       │   │   ├── migrations/     # Migraciones de base de datos
│       │   │   ├── connections/    # Conexiones a bases de datos
│       │   │   └── storage/        # Almacenamiento (SQLite, Chroma, etc.)
│       │   └── security/           # Funciones de seguridad
│       │       ├── jwt/            # Manejo de JWT
│       │       ├── encryption/     # Encriptación
│       │       └── access/         # Verificación de accesos/permisos
│       │
│       ├── providers/              # Proveedores externos (ver README en providers/)
│       │
│       ├── utils/                  # Funciones reutilizables/helpers
│       │   ├── formatters/         # Formateo de texto, fechas, etc.
│       │   └── helpers/            # Funciones auxiliares generales
│       │
│       ├── routes/                 # Definición de rutas HTTP
│       │   └── *.py                # Archivos de rutas por recurso
│       │
│       ├── controllers/            # Comunicación con services + formateo respuestas HTTP
│       │   └── *.py                # Un controller por recurso/funcionalidad
│       │
│       └── services/               # Lógica de negocio
│           ├── *.py                # Services que conectan a DB directamente
│           └── *.py                # Services que conectan a otros services/providers
│
├── frontend/               # Frontend (pendiente de definir)
│   └── [por definir]
│
└── docs/                   # Documentación del proyecto
    └── architecture.md     # Este archivo
```

---

## Responsabilidades por Capa

### Core (`core/`)

| Carpeta | Responsabilidad |
|---------|-----------------|
| `config/` | Configuraciones públicas del backend. **No** datos sensibles (esos van en `.env`). Incluye `config.json` para accesos de agentes (tools, MCPs, proveedores), permitiendo habilitar/deshabilitar accesos desde un solo archivo. |
| `config/agents/mainAgents/` | Prompts en Markdown de los agentes principales. |
| `config/agents/subAgents/` | Prompts en Markdown de los sub-agentes (usados por agentes principales). |
| `db/` | Todo lo relacionado a persistencia: migraciones, conexiones, almacenamiento (SQLite, Chroma). |
| `security/` | Autenticación (JWT), encriptación, autorización/verificación de accesos. |

### Providers (`providers/`)

Ver `providers/README.md` para detalles. Contiene integraciones con servicios externos.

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

---

## Flujo de Request

```
Request → Routes → Controllers → Services → (DB / Providers / Otros Services)
                                    ↓
                              Response ← Controllers ← Routes
```

---

## Convenciones

1. **Separación estricta**: Controllers no acceden a DB directamente; usan services.
2. **Config centralizada**: `core/config/config.json` para accesos de agentes (fácil auditoría).
3. **Prompts en Markdown**: Agents y sub-agents en `.md` dentro de `core/config/agents/`.
4. **Variables sensibles**: Solo en `.env`, nunca en `config.json` ni código.
5. **Services puros**: Sin dependencias de framework HTTP; testables aisladamente.

---

## Próximos Pasos

- [ ] Definir estructura del frontend
- [ ] Crear archivos de configuración base (`config.json`, `.env.example`)
- [ ] Implementar esquema de base de datos inicial
- [ ] Definir providers necesarios