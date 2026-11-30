# CheckList de entrega — SzClient

Seguimiento de los entregables exigidos por la guía del proyecto final y del avance del desarrollo.

- **Curso:** Tópicos Especiales II — U.T.P. / F.I.S.C. — 1GS-241 II 2026
- **Profesor:** Regis Rivera
- **Tema enviado:** plataforma conversacional de agentes de IA con multiagente, workspaces y herramientas
  autorizadas
- **Entrega en MS Teams:** 16 de diciembre de 2026, 17:30
- **Exposición:** 16 de diciembre, 18:30–20:30, salón 3-320 (máx. 4 min, máx. 5 láminas)
- **Ponderación:** 40 % repo / issues / commits / specs / aplicación / temas aplicados ·
  60 % presentación y respuesta a dudas

Leyenda: ✅ listo · 🟡 en curso · ⬜ pendiente · ❌ riesgo

---

## 1. Entregables exigidos

| # | Entregable | Estado | Evidencia | Pendiente |
|---|---|---|---|---|
| 1 | Repositorio Git con uso de branch | 🟡 | `github.com/RamsesSzobotka/SzClient`, 2 commits en `main` | Ramas por issue (`feat/SZ-01-entorno`) |
| 2 | Issues | 🟡 | `docs/issues.md` con 23 issues del MVP | Crear las issues en GitHub con los títulos del backlog |
| 3 | Commits identificables (humano / agente) | 🟡 | 2 commits iniciales | Marcar cada commit con su origen (regla en `szclient-git-workflow`) |
| 4 | PRs o equivalente | ⬜ | — | Un PR por issue hacia `main` |
| 5 | Pruebas automatizadas | ⬜ | — | SZ-20 (pytest) y SZ-21 (runner frontend por decidir) |
| 6 | Historial de cambios | ✅ | `git log` + `docs/Ai-Development-log.md` | Mantener ambos |
| 7 | Pruebas unitarias | ⬜ | — | SZ-20: rutas seguras, aprobación, permisos por agente |
| 8 | Modelo de datos | 🟡 | Diseñado en `docs/issues.md` (SZ-03) | `backend/docs/data-model.md` con diagrama ER |
| 9 | Diagrama de arquitectura (final) | 🟡 | `docs/architecture.md` con árbol y flujo | Diagrama Mermaid de alto nivel: original vs final |
| 10 | README | 🟡 | `backend/README.MD`, `frontend/README.MD` | `README.md` raíz con proyecto, stack y cómo ejecutar |
| 11 | AI Development Log | ✅ | `docs/Ai-Development-log.md` | Ahora incluye el enlace al commit |
| 12 | Specs (outcome, arquitectura, reglas de negocio, API, criterios de aceptación, ai-log) | 🟡 | `PRD.MD`, `architecture.md`, `ui-spec.md`, `issues.md` | Faltan `docs/specs/business-rules.md` y `docs/specs/api.md` |

## 2. Aspectos técnicos evaluados

| Aspecto | Estado | Evidencia | Pendiente |
|---|---|---|---|
| Multiagente con un rol por agente | ✅ | PRD §4: Plan, Build y subagentes | Implementación en SZ-10 y SZ-11 |
| Modelo local y en nube | ✅ | PRD §7 y `docs/architecture.md` | SZ-05 |
| Uso de MCP | 🟡 | `core/config/config.json` con `mcp.servers`, formato documentado en `backend/docs/mcp.md` | **Pendiente clave:** la guía pide integrar MCP de verdad. SZ-12 (definición y persistencia) y SZ-24 (conexión real y herramientas para los agentes) |
| Skills y Markdowns | ✅ | 7 skills en `.opencode/skills/` | Crear los prompts de Plan y Build en `core/config/agents/mainAgents/` (dentro de SZ-11) |
| Cualquier lenguaje | ✅ | Python + TypeScript | — |

## 3. Ciclo del proyecto

| Etapa | Estado | Evidencia |
|---|---|---|
| Idea | ✅ | Tema enviado al profesor |
| Descubrimiento | ✅ | `docs/PRD.MD`, `docs/PROJECT_ANALYSIS.md` (proyecto anterior) |
| Requerimientos | ✅ | RF-01..RF-16 en el PRD |
| Backlog | ✅ | `docs/issues.md` (23 issues) |
| UX/UI | ✅ | `frontend/docs/ui-spec.md` con mockups |
| Arquitectura | ✅ | `docs/architecture.md` (original y ajustes documentados) |
| Desarrollo | 🟡 | Empieza con SZ-01 |
| Code review | ⬜ | Reglas en `szclient-git-workflow` y `szclient-docs`; falta aplicar |
| Testing | ⬜ | SZ-20 y SZ-21 |
| Deployment | ⬜ | ❗ Definir cómo se entrega la app de escritorio (instalador o ejecución local documentada) |
| Feedback | ⬜ | Revisión con el profesor el 16 de diciembre |
| Mejoras | ⬜ | Backlog posterior |

## 4. Reglas de trabajo (obligatorias)

- Flujo por issue: `issue → rama → commits → PR a main`. Sin issue relacionada, el cambio se queda en
  la rama actual.
- Todo commit en español, con estilo Conventional Commits y su origen identificado:
  `Origen: agente` o `Origen: humano`; los de agente llevan además `Co-Authored-By:` con el modelo.
- Cada commit queda registrado en `docs/Ai-Development-log.md` con **enlace al commit**.
- Antes de un PR: revisar archivos que afectan documentación, ejecutar los tests existentes y
  verificar que `docs/architecture.md` sigue siendo válido.
- No se modifica un test para forzar un resultado positivo: primero se diagnostica el fallo.

## 5. Avance por fases

| Fase | Issues | Estado |
|---|---|---|
| F0 Cimientos | SZ-01 entorno, SZ-02 configuración, SZ-03 esquema | ⬜ |
| F1 Backend | SZ-04..SZ-13 y SZ-24 (workspaces, proveedores, SSE, chats, tools, comandos, agentes, orquestación, MCP, RAG) | ⬜ |
| F2 Frontend | SZ-14..SZ-19 (AppShell, chat, panel de contexto, aprobación, configuración, agentes/modelos) | ⬜ |
| F3 Calidad | SZ-20..SZ-23 (tests backend, tests frontend, CI, documentación) | ⬜ |

## 6. Plan mínimo de entrega (ruta crítica)

Con 16 días hasta la entrega, la ruta que garantiza cumplir todos los entregables:

1. **SZ-01** entorno ejecutable (backend y frontend levantándose).
2. **SZ-02, SZ-03** configuración y esquema con Alembic.
3. **SZ-04, SZ-05** workspaces seguros y proveedor Ollama.
4. **SZ-06, SZ-07** streaming SSE, chats e historial.
5. **SZ-08, SZ-09** herramientas de archivos y comandos con aprobación.
6. **SZ-11** orquestación Plan/Build con prompts en Markdown.
7. **SZ-14, SZ-15** AppShell y chat completo.
8. **SZ-16, SZ-17** panel de contexto y aprobación en la interfaz.
9. **SZ-10** CRUD de agentes (si el tiempo alcanza).
10. **SZ-20** tests backend de seguridad y rutas.

Quedan como **estirables** si sobra tiempo: RAG (SZ-13), MCP completo (SZ-12 y SZ-24), pantallas secundarias
(SZ-18, SZ-19), CI (SZ-22) y tests de frontend (SZ-21).

## 7. Presentación — guion de 5 láminas

1. **Problema y objetivo** — qué resuelve SzClient y para quién.
2. **Arquitectura** — diagrama de alto nivel original vs final, con los cambios explicados.
3. **Multiagente y control** — Plan, Build, subagentes, herramientas y aprobación humana.
4. **Entrega** — modelo de datos, backlog, specs y pruebas (4 elementos de la lista de entregables).
5. **AI Development Log** — evidencia del trabajo con IA y demo en vivo.

## 8. Riesgos y decisiones pendientes

| Riesgo | Impacto | Mitigación |
|---|---|---|
| 23 issues para 16 días | Alto | Seguir la ruta crítica de la sección 6 y declarar el resto como extras |
| Historial sin issues, ramas ni PRs | Alto | Crear la primera issue y rama en cuanto se apruebe el backlog |
| MCP fuera de la ruta crítica | Medio | Decisión del usuario: MCP queda como extra. Si no alcanza el tiempo, se justifica en la presentación como trabajo futuro planificado |
| “Deployment” sin definir | Medio | Documentar instalación/empaquetado de la app de escritorio |
| Diagramas de arquitectura y modelo de datos pendientes | Medio | Producirlos al cerrar la fase 1 |
| Specs incompletas | Medio | Escribir reglas de negocio y contrato de API |
| Pruebas de frontend sin runner | Bajo | Decidirlo en SZ-21; si no alcanza, priorizar tests de backend |
| Sujeto a cambios de arquitectura ya comunicados | Bajo | Queda registrado en `docs/architecture.md` y en el AI Development Log |

## 9. Mantenimiento de esta lista

- Se actualiza al cerrar cada issue: marcar el ítem y pegar el enlace del PR.
- Cada cambio de este checklist se registra en `docs/Ai-Development-log.md`.
- Si el profesor agrega requisitos, se añaden como filas nuevas en la sección 1 o 2.
