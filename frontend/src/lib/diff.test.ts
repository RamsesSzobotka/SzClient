import { describe, expect, it } from 'vitest'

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

describe('diff', () => {
  it('cuenta altas y bajas sin contar cabeceras', () => {
    expect(diffStats(diff)).toEqual({ additions: 2, deletions: 1 })
  })

  it('clasifica cabeceras, altas, bajas y contexto', () => {
    const kinds = parseDiff(diff).map((line) => line.kind)
    expect(kinds).toEqual(['head', 'head', 'head', 'ctx', 'del', 'add', 'add', 'ctx'])
  })

  it('un diff nulo o vacío no produce líneas ni cambios', () => {
    expect(parseDiff(null)).toEqual([])
    expect(diffStats(null)).toEqual({ additions: 0, deletions: 0 })
  })

  it('quita las cabeceras para concatenar diffs de varias operaciones', () => {
    expect(stripFileHeaders(diff)).toBe(diff.split('\n').slice(2).join('\n'))
    expect(stripFileHeaders(null)).toBe('')
  })

  it('dentro de un hunk, el contenido que empieza por guiones o más es cambio', () => {
    const hunk = ['@@ -1 +1 @@', '--- comentario viejo', '+++ comentario nuevo'].join('\n')
    expect(diffStats(hunk)).toEqual({ additions: 1, deletions: 1 })
  })
})
