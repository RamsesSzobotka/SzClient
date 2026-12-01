---
name: szclient-testing
description: Testing rules for SzClient (run before PR, diagnose red tests, never weaken tests to pass, required coverage for permission and path checks). Trigger: load when writing, running or fixing tests in backend or frontend.
license: Apache-2.0
metadata:
  author: szclient
  version: "1.0"
---

# SzClient Testing

## Order of operations

1. If tests exist, run them before claiming work is done or opening a PR.
2. Report the exact command and the real result (pass/fail counts). Never summarize as "passing"
   without output.
3. A red test blocks the PR until it is green or the user accepts the failure with a reason.

## When a test fails

1. Read the failure and reproduce it in isolation.
2. Decide where the bug is: production code, environment, or the test itself.
3. Fix production code when the test describes correct behavior.

**Never** delete, skip, weaken or rewrite a test just to get a green run. Do not change an
assertion to match current output without proof that the expectation is wrong.

A test may only change when there is evidence it is wrong:

- the behavior changed on purpose and the spec says so,
- the test asserts obsolete or incorrect behavior,
- the test itself is broken (bad fixture, wrong setup).

In that case: explain the evidence, get user confirmation, then change the test in the same commit
as the behavior it describes.

## What must be tested

Backend, non-negotiably:

- Tool permission enforcement per agent profile (Plan vs Build).
- Command execution blocked until approval, and re-approval when the command changes.
- Path resolution rejecting `..`, absolute paths and symlinks that escape the workspace root.

Any new non-trivial logic (a branch, loop, parser, money or security rule) gets at least one small
test. Trivial changes do not need one.

## Commands

```bash
cd backend && uv run pytest
```

Frontend: no test framework is defined yet. Do not add one without asking; use whatever the repo
adopts and document the command in `frontend/docs/`.
