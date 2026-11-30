# SzClient — Backend

Servicio Python/FastAPI. Concentra la lógica de negocio, la persistencia, los proveedores de modelos
y las herramientas de archivos y comandos. El frontend lo consume **solo** mediante su API HTTP.

## Tecnologías

| Área | Tecnología |
|---|---|
| Lenguaje | Python |
| Framework | FastAPI |
| Gestión de dependencias | uv |
| ORM | SQLAlchemy |
| Migraciones | Alembic |
| Base de datos | SQLite |
| Búsqueda vectorial | ChromaDB (opcional, RAG) |
| Modelos locales | Ollama |
| Modelos cloud | APIs externas compatibles |

## Estructura

La estructura y las responsabilidades por capa están en
[`docs/architecture.md`](../docs/architecture.md). Ese documento es la fuente de verdad: no crear
carpetas ni capas nuevas sin actualizarlo y sin aprobación previa.

Punto de entrada actual: `Main.py`.

## Comandos

```bash
uv sync                     # instalar dependencias desde el lockfile
uv add <paquete>            # agregar dependencia
uv run alembic upgrade head # aplicar migraciones
uv run pytest               # ejecutar tests
```

## Reglas

- Flujo único: `routes → controllers → services → (core/db | providers)`.
- Controllers no acceden a base de datos; todo pasa por services.
- Providers no contienen lógica de negocio ni acceden a base de datos.
- Configuración pública en `core/config/config.json`; secretos solo en `.env`.
- Permisos de herramientas y aislamiento del workspace se validan en el backend al ejecutar.
- Textos visibles al usuario final en español.

## Documentación

- [`docs/PRD.MD`](../docs/PRD.MD) — requisitos del producto.
- [`docs/architecture.md`](../docs/architecture.md) — arquitectura y capas.
- [`docs/Ai-Development-log.md`](../docs/Ai-Development-log.md) — registro de cambios de IA.
- `backend/docs/` — documentación exclusiva del backend.

## Estado

Esqueleto inicial. Los archivos de `core/` y `Main.py` están vacíos; aún no hay aplicación
ejecutable.
