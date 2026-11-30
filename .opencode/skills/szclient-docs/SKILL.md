---
name: SzClient Documentation
description: Documentation rules for SzClient (three separated levels, architecture.md as source of truth, READMEs, AI development log). Trigger: load before writing or updating any file under docs/, backend/docs/, frontend/docs/ or a README.
license: Apache-2.0
metadata:
  author: szclient
  version: "1.0"
---

# SzClient Documentation

## Three levels, strictly separated

| Level | Files | Scope | Must not contain |
|---|---|---|---|
| Root | `docs/` (`PRD.MD`, `architecture.md`, `Ai-Development-log.md`) | Whole project: product, architecture, process | Implementation details of one side |
| Backend | `backend/docs/` | Backend only | Frontend content |
| Frontend | `frontend/docs/` | Frontend only | Backend content |

Never duplicate a document across levels. Write it once and link to it.

## architecture.md

`docs/architecture.md` is the single source of truth for structure: folders, layers,
responsibilities, request flow.

- Update it in the same change that alters the structure or a responsibility.
- If a change deviates from the documented architecture, stop and ask before editing structure.
- If an approved deviation happens, record it in `architecture.md` and in the PR body.
- Keep the "Próximos Pasos" checklist honest; remove items once done.

## READMEs

`backend/README.MD` and `frontend/README.MD` each describe their own side: technologies,
how to install/run/test, entry points, and links to their docs.

- Update them when the stack, commands or entry points change.
- No cross-side content: the backend README does not explain the frontend and vice versa.
- Root-level general information lives in `docs/`, not in either README.

## AI development log

`docs/Ai-Development-log.md` is append-only. One row per change made by an AI agent, added together
with the change:

| Acción | Modelo | Razón | Fecha | Commit |
|---|---|---|---|---|
| What changed, short and concrete | Exact model name | User request, bug, spec, review finding | YYYY-MM-DD | Link to the commit |

Rules:

- `Acción`: a verb plus the object. "Documentar reglas de arquitectura", not "trabajo".
- `Modelo`: the model that produced the change.
- `Razón`: the trigger, not a restatement of the action.
- `Fecha`: ISO date, `YYYY-MM-DD`.
- `Commit`: `https://github.com/RamsesSzobotka/SzClient/commit/<hash>`. A commit cannot contain its
  own hash, so the row is completed in the next commit or in the same PR.
- Append at the end; do not rewrite past rows.
- Never log secrets, tokens or personal data.

## Language and style

- Spanish, direct sentences, present tense.
- Short sections and tables over long paragraphs.
- Update or delete stale content instead of adding a note next to it.
