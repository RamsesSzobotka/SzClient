# Spec: Criterios de aceptación

Criterios del MVP (PRD §14) con su estado real en `dev`. Todos están cubiertos por la interfaz y el
backend; la columna "Verificación" indica dónde se comprueba.

| # | Criterio | Estado | Verificación |
|---|---|---|---|
| 1 | Iniciar una conversación y seleccionar un modelo local o cloud. | Cumple | `POST /chats/{id}/messages/stream`, `GET /models`; selector del composer |
| 2 | Crear un agente especializado describiendo su función en lenguaje natural. | Cumple | `POST /agents/proposals`; Configuración → Agentes |
| 3 | Consultar y administrar los agentes creados. | Cumple | CRUD `/agents` y `PUT /agents/{id}/permissions` |
| 4 | Delegar una tarea a un agente especializado y recibir su resultado. | Cumple | `agent_runs`, `delegate_task`, `GET /chats/{id}/agent-runs` |
| 5 | Crear un workspace y asociarlo a una carpeta del sistema. | Cumple | `/workspaces` y selector de proyecto por chat |
| 6 | Seleccionar Plan y analizar archivos sin poder modificarlos. | Cumple | Restricción de `AgentService` a herramientas de lectura |
| 7 | Seleccionar Build y crear o modificar archivos. | Cumple | Herramientas de workspace con diff en `workspace_changes` |
| 8 | Intentar ejecutar un comando y recibir una solicitud de aprobación. | Cumple | `run_command` → `authorization_requests` |
| 9 | Aprobar o denegar el comando desde la interfaz. | Cumple | Evento `aprobacion` y `POST /authorizations/{id}/decision` |
| 10 | Conservar conversaciones y ejecuciones tras reiniciar. | Cumple | SQLite + migraciones Alembic al arrancar |

## Requisitos funcionales

| Requisito | Estado |
|---|---|
| RF-01..RF-03 modelos locales, cloud y selección | Cumple |
| RF-04..RF-07 agentes, delegación y resultados | Cumple |
| RF-08..RF-09 workspaces y asociación a conversaciones | Cumple |
| RF-10..RF-11 Plan/Build y permisos por agente | Cumple |
| RF-12..RF-14 archivos, búsqueda y comandos con autorización | Cumple |
| RF-15..RF-16 historial y ejecuciones registradas | Cumple |

## Criterios no funcionales

| Criterio | Cómo se garantiza |
|---|---|
| Aislamiento del workspace | Validación de rutas en el backend al ejecutar cada herramienta |
| Seguridad de credenciales | Fernet en `providers`; secretos solo en `.env` o `config.json` local |
| Trazabilidad | `agent_runs`, `authorization_requests`, `workspace_changes`, AI Development Log |
| Calidad | 193 tests de backend (192 pasan y 1 se omite en Windows), 40 de frontend y CI con lint, tipos, tests y build |
| Mantenibilidad | Capas `routes → controllers → services` y features sin dependencias cruzadas |

## Regresión

Cada criterio de seguridad tiene test propio: escape de ruta, comando sin aprobación, permisos por
agente y aprobación consumida. Ver `backend/tests/` y `frontend/src/**/*.test.ts(x)`.
