export interface DiffLine {
  kind: 'add' | 'del' | 'ctx' | 'head'
  text: string
}

export interface DiffStats {
  additions: number
  deletions: number
}

const FILE_HEADERS = ['diff ', 'index ', '--- ', '+++ ']

export function parseDiff(diff: string | null): DiffLine[] {
  if (!diff) return []

  let inHunk = false
  return diff.replace(/\r\n/g, '\n').split('\n').map((text) => {
    if (text.startsWith('@@')) {
      inHunk = true
      return { kind: 'head', text }
    }
    if (!inHunk && FILE_HEADERS.some((prefix) => text.startsWith(prefix))) {
      return { kind: 'head', text }
    }
    if (text.startsWith('+')) return { kind: 'add', text }
    if (text.startsWith('-')) return { kind: 'del', text }
    return { kind: 'ctx', text }
  })
}

export function diffStats(diff: string | null): DiffStats {
  let additions = 0
  let deletions = 0

  for (const line of parseDiff(diff)) {
    if (line.kind === 'add') additions += 1
    else if (line.kind === 'del') deletions += 1
  }

  return { additions, deletions }
}
