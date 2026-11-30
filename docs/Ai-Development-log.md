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
| Excluir secretos, entornos y artefactos del repositorio | MiniMax-M3.1-Flash | Evitar versionar `.env`, entornos virtuales y compilados | 2026-11-30 | pendiente |
| Documentar arquitectura, capas, streaming SSE y configuración centralizada | MiniMax-M3.1-Flash | Alinear el documento de arquitectura con la estructura real y las decisiones tomadas | 2026-11-30 | pendiente |
| Crear la especificación visual de la interfaz con mockups | MiniMax-M3.1-Flash | Reutilizar el diseño de la versión anterior con reglas propias de SzClient | 2026-11-30 | pendiente |
| Agregar skills operativas del proyecto por área | MiniMax-M3.1-Flash | Codificar convenciones, backend, frontend, git, testing, documentación y UI/UX | 2026-11-30 | pendiente |
| Documentar tecnologías, comandos y flujo de trabajo en los README | MiniMax-M3.1-Flash | Referencia rápida por lado del proyecto y entrada general del repositorio | 2026-11-30 | pendiente |
| Definir el backlog de issues del MVP | MiniMax-M3.1-Flash | Iniciar el flujo issue → rama → commits → PR a main | 2026-11-30 | pendiente |
| Registrar los entregables del profesor y el plan de entrega | MiniMax-M3.1-Flash | Verificar cobertura de la entrega y tener seguimiento del avance | 2026-11-30 | pendiente |
| Mover el análisis del proyecto anterior al directorio de documentación | MiniMax-M3.1-Flash | El documento sirve de referencia y no debe quedar en la raíz | 2026-11-30 | pendiente |
| Definir la configuración de servidores MCP en el backend | MiniMax-M3.1-Flash | La guía exige integrar MCP de verdad, con definición manual o desde la aplicación | 2026-11-30 | pendiente |
