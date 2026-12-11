import type { McpServerConfig } from '../../types/Mcp'

export type McpServerType = 'local' | 'remote'
export type McpFormTab = 'standard' | 'advanced'

export interface McpHeaderRow {
  name: string
  value: string
}

export interface McpServerFormValue {
  name: string
  type: McpServerType
  command: string
  cwd: string
  url: string
  headers: McpHeaderRow[]
  advanced: string
  tab: McpFormTab
}

export const EMPTY_MCP_FORM: McpServerFormValue = {
  name: '',
  type: 'local',
  command: '',
  cwd: '',
  url: '',
  headers: [{ name: '', value: '' }],
  advanced: '',
  tab: 'standard',
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

export type McpHeadersResult =
  | { ok: true; headers: Record<string, string> }
  | { ok: false; error: string }

export function mcpHeadersFromRows(rows: McpHeaderRow[]): McpHeadersResult {
  const headers: Record<string, string> = {}
  const seen = new Set<string>()

  for (const row of rows) {
    const name = row.name.trim()
    const value = row.value.trim()
    if (!name && !value) continue
    if (!name || !value) {
      return { ok: false, error: 'Cada cabecera necesita nombre y valor.' }
    }
    const key = name.toLowerCase()
    if (seen.has(key)) {
      return { ok: false, error: 'Hay cabeceras duplicadas (sin distinguir mayúsculas).' }
    }
    seen.add(key)
    headers[name] = value
  }

  return { ok: true, headers }
}

export function mcpFormFromDefinition(
  name: string,
  config: McpServerConfig,
): McpServerFormValue {
  const rows =
    config.type === 'remote'
      ? Object.entries(config.headers ?? {}).map(([key, value]) => ({
          name: key,
          value,
        }))
      : []

  return {
    name,
    type: config.type,
    command: config.type === 'local' ? config.command.join(' ') : '',
    cwd: config.type === 'local' ? config.cwd ?? '' : '',
    url: config.type === 'remote' ? config.url : '',
    headers: rows.length > 0 ? rows : [{ name: '', value: '' }],
    advanced: JSON.stringify(config, null, 2),
    tab: 'standard',
  }
}

export type McpDefinitionResult =
  | { ok: true; definition: Record<string, unknown> }
  | { ok: false; error: string }

export function mcpDefinitionFromForm(form: McpServerFormValue): McpDefinitionResult {
  if (form.tab === 'advanced') {
    if (!form.advanced.trim()) {
      return { ok: false, error: 'El JSON avanzado está vacío.' }
    }
    let parsed: unknown
    try {
      parsed = JSON.parse(form.advanced) as unknown
    } catch {
      return { ok: false, error: 'El JSON avanzado no es válido.' }
    }
    if (!isObject(parsed)) {
      return { ok: false, error: 'El JSON avanzado debe ser un objeto.' }
    }
    return { ok: true, definition: parsed }
  }

  const definition: Record<string, unknown> = { type: form.type }

  if (form.type === 'local') {
    const command = form.command.trim().split(/\s+/).filter(Boolean)
    if (command.length === 0) {
      return { ok: false, error: 'Escribe el comando del servidor.' }
    }
    definition.command = command
    if (form.cwd.trim()) definition.cwd = form.cwd.trim()
  } else {
    const url = form.url.trim()
    if (!url) return { ok: false, error: 'Escribe la URL del servidor.' }
    definition.url = url

    const headers = mcpHeadersFromRows(form.headers)
    if (!headers.ok) return headers
    definition.headers = headers.headers
  }

  return { ok: true, definition }
}

export function mcpAdvancedPrefill(form: McpServerFormValue): string {
  if (form.advanced.trim()) return form.advanced
  const result = mcpDefinitionFromForm({ ...form, tab: 'standard' })
  return result.ok ? JSON.stringify(result.definition, null, 2) : ''
}
