import assert from 'node:assert/strict'
import test from 'node:test'

import { diffStats, parseDiff, stripFileHeaders } from './diff.ts'

const diff = [
  '--- a/src/App.tsx',
  '+++ b/src/App.tsx',
  '@@ -1,3 +1,4 @@',
  ' const a = 1',
  '-const b = 2',
  '+const b = 3',
  '+const c = 4',
  '',
].join('\n')

test('cuenta altas y bajas sin contar cabeceras', () => {
  assert.deepEqual(diffStats(diff), { additions: 2, deletions: 1 })
})

test('clasifica cabeceras, altas, bajas y contexto', () => {
  const kinds = parseDiff(diff).map((line) => line.kind)
  assert.deepEqual(kinds, ['head', 'head', 'head', 'ctx', 'del', 'add', 'add', 'ctx'])
})

test('un diff nulo o vacío no produce líneas ni cambios', () => {
  assert.deepEqual(parseDiff(null), [])
  assert.deepEqual(diffStats(null), { additions: 0, deletions: 0 })
})

test('quita las cabeceras para concatenar diffs de varias operaciones', () => {
  assert.equal(stripFileHeaders(diff), diff.split('\n').slice(2).join('\n'))
  assert.equal(stripFileHeaders(null), '')
})

test('dentro de un hunk, el contenido que empieza por guiones o más es cambio', () => {
  const hunk = ['@@ -1 +1 @@', '--- comentario viejo', '+++ comentario nuevo'].join('\n')
  assert.deepEqual(diffStats(hunk), { additions: 1, deletions: 1 })
})
