---
name: szclient-git-workflow
description: Workflow for changes in SzClient (issue → branch → commits → PR to main, Spanish conventional commits, pre-PR documentation and test gate). Trigger: load before creating a branch, committing, pushing or opening a pull request.
license: Apache-2.0
metadata:
  author: szclient
  version: "1.0"
---

# SzClient Git Workflow

`main` is the integration branch. Work reaches it through a pull request, never by direct push.

## Two modes

| Situation | Flow |
|---|---|
| Change is tied to an issue | issue → branch → commits → PR to `main` |
| Change is not tied to an issue | Stay on the current branch, commit there. No new branch, no PR unless asked |

Do not invent an issue number. If no issue exists and none was given, use mode 2.

## Branches

Pattern: `<type>/<issue>-<short-slug>`, for example `feat/12-crear-agentes`.

`type`: `feat`, `fix`, `refactor`, `docs`, `test`, `chore`. Lowercase, hyphens, no spaces.

## Commits

- Spanish, Conventional Commits style: `feat: agregar creación de agentes`, `fix: validar ruta del workspace`.
- Imperative, lowercase after the colon, no trailing period.
- One logical change per commit. Do not mix refactor, feature and formatting.
- **Every commit states who made it** with a trailer:

  ```
  feat: agregar streaming SSE

  Origen: agente
  Co-Authored-By: DeepSeek V4.1 Flash Free <agent@szclient.local>
  ```

  - Agent commits: `Origen: agente` plus `Co-Authored-By:` with the exact model.
  - Human commits: `Origen: humano` and no co-author trailer.
- Every commit is registered in `docs/Ai-Development-log.md` **with the link to the commit**
  (`https://github.com/RamsesSzobotka/SzClient/commit/<hash>`). A commit cannot contain its own
  hash, so the log row is completed in the following commit or in the same PR.
- Never commit `.env`, credentials or generated files the repo ignores.
- Do not use `--no-verify` or skip hooks.

## Pre-PR gate — run all of it, report real output

1. **Scope**: `git status --short` and `git diff main...HEAD`. No unrelated or accidental files.
2. **Documentation impact**: check the changed files against `docs/architecture.md`,
   the relevant level docs (`backend/docs/` or `frontend/docs/`) and the READMEs. Update what the
   change made stale.
3. **Deviation**: if the implementation moved away from the original plan, document it in the
   matching doc and mention it in the PR body.
4. **Tests**: if tests exist, run them. All must pass before the PR. If a test fails, diagnose it
   first; see `szclient-testing` — never edit a test to turn it green.
5. **AI log**: append the row in `docs/Ai-Development-log.md` (`Acción | Modelo | Razón | Fecha | Commit`)
   with the link to the commit that carries the change.
6. **Architecture**: if the change requires an architecture change and it was not approved, stop.

```bash
git status --short
git diff main...HEAD --stat
git diff main...HEAD
```

## Pull request

- Title in Spanish, same style as a commit.
- Body in Spanish with: **Qué** (what changed), **Por qué** (reason/issue), **Cómo probar**
  (steps), **Issue** (`Closes #N` when applicable), and any documented deviation.
- Base branch: `main`. Keep the PR focused; no drive-by refactors.
- Never force-push `main` or rewrite pushed history on a shared branch.
