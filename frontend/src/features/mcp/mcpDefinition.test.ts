import { describe, expect, it } from 'vitest'

import {
  EMPTY_MCP_FORM,
  mcpAdvancedPrefill,
  mcpDefinitionFromForm,
  mcpFormFromDefinition,
} from './mcpDefinition.ts'

const REMOTE_STANDARD = {
  ...EMPTY_MCP_FORM,
  name: 'remoto',
  type: 'remote' as const,
  url: 'https://mcp.example.com',
}

describe('mcpDefinition', () => {
  it('la pestaña estándar divide el comando en argv y recorta el directorio', () => {
    const result = mcpDefinitionFromForm({
      ...EMPTY_MCP_FORM,
      name: 'files',
      command: '  python   server.py ',
      cwd: ' /tmp/ws ',
    })

    expect(result).toEqual({
      ok: true,
      definition: { type: 'local', command: ['python', 'server.py'], cwd: '/tmp/ws' },
    })
  })

  it('un servidor remoto exige URL en la pestaña estándar', () => {
    const result = mcpDefinitionFromForm({ ...REMOTE_STANDARD, url: '   ' })

    expect(result.ok).toBe(false)
  })

  it('las cabeceras estándar aceptan valores reales y las filas vacías se ignoran', () => {
    const result = mcpDefinitionFromForm({
      ...REMOTE_STANDARD,
      headers: [
        { name: ' MCP_API_KEY ', value: ' Bearer sk-real ' },
        { name: '', value: '' },
        { name: '  ', value: ' ' },
      ],
    })

    expect(result).toEqual({
      ok: true,
      definition: {
        type: 'remote',
        url: 'https://mcp.example.com',
        headers: { MCP_API_KEY: 'Bearer sk-real' },
      },
    })
  })

  it('sin filas útiles las cabeceras quedan vacías', () => {
    const result = mcpDefinitionFromForm({
      ...REMOTE_STANDARD,
      headers: [{ name: '', value: '' }],
    })

    expect(result).toEqual({
      ok: true,
      definition: { type: 'remote', url: 'https://mcp.example.com', headers: {} },
    })
  })

  it('una fila a medias, un nombre vacío o duplicados devuelven error', () => {
    const partial = mcpDefinitionFromForm({
      ...REMOTE_STANDARD,
      headers: [{ name: 'X-Key', value: '' }],
    })
    const noName = mcpDefinitionFromForm({
      ...REMOTE_STANDARD,
      headers: [{ name: '  ', value: '{env:KEY}' }],
    })
    const duplicate = mcpDefinitionFromForm({
      ...REMOTE_STANDARD,
      headers: [
        { name: 'X-Key', value: 'a' },
        { name: 'x-key', value: 'b' },
      ],
    })

    expect(partial.ok).toBe(false)
    if (!partial.ok) expect(partial.error).toMatch(/cabecera/i)
    expect(noName.ok).toBe(false)
    if (!noName.ok) expect(noName.error).toMatch(/cabecera/i)
    expect(duplicate.ok).toBe(false)
    if (!duplicate.ok) expect(duplicate.error).toMatch(/duplicad/i)
  })

  it('la pestaña avanzada acepta un remoto con secretos literales', () => {
    const advanced = JSON.stringify({
      type: 'remote',
      url: 'https://mcp.example.com',
      headers: { Authorization: 'Bearer sk-real' },
      disabled: true,
      timeout: { startup: 5000 },
    })

    const result = mcpDefinitionFromForm({
      ...EMPTY_MCP_FORM,
      name: 'remoto',
      advanced,
      tab: 'advanced',
    })

    expect(result).toEqual({
      ok: true,
      definition: {
        type: 'remote',
        url: 'https://mcp.example.com',
        headers: { Authorization: 'Bearer sk-real' },
        disabled: true,
        timeout: { startup: 5000 },
      },
    })
  })

  it('la pestaña avanzada usa el JSON completo de un local', () => {
    const advanced = JSON.stringify({
      type: 'local',
      command: ['python', 'server.py'],
      cwd: '/tmp/ws',
      environment: { TOKEN: '{env:TOKEN}' },
      disabled: false,
    })

    const result = mcpDefinitionFromForm({
      ...EMPTY_MCP_FORM,
      advanced,
      tab: 'advanced',
    })

    expect(result).toEqual({
      ok: true,
      definition: {
        type: 'local',
        command: ['python', 'server.py'],
        cwd: '/tmp/ws',
        environment: { TOKEN: '{env:TOKEN}' },
        disabled: false,
      },
    })
  })

  it('la pestaña activa decide qué se guarda', () => {
    const form = {
      ...REMOTE_STANDARD,
      headers: [{ name: 'X-Key', value: '{env:KEY}' }],
      advanced: '{"type":"remote","url":"https://otro.example.com","disabled":true}',
    }

    expect(mcpDefinitionFromForm({ ...form, tab: 'standard' })).toEqual({
      ok: true,
      definition: {
        type: 'remote',
        url: 'https://mcp.example.com',
        headers: { 'X-Key': '{env:KEY}' },
      },
    })
    expect(mcpDefinitionFromForm({ ...form, tab: 'advanced' })).toEqual({
      ok: true,
      definition: { type: 'remote', url: 'https://otro.example.com', disabled: true },
    })
  })

  it('un JSON avanzado vacío, inválido o que no es objeto devuelve error', () => {
    for (const advanced of ['', '{"type":', '[1, 2]']) {
      const result = mcpDefinitionFromForm({ ...EMPTY_MCP_FORM, tab: 'advanced', advanced })
      expect(result.ok).toBe(false)
    }
  })

  it('editar un servidor llena filas y JSON avanzado con la definición completa', () => {
    const form = mcpFormFromDefinition('remoto', {
      type: 'remote',
      url: 'https://mcp.example.com',
      headers: { Authorization: '{env:TOKEN}' },
      disabled: true,
    })

    expect(form.headers).toEqual([{ name: 'Authorization', value: '{env:TOKEN}' }])
    expect(JSON.parse(form.advanced)).toEqual({
      type: 'remote',
      url: 'https://mcp.example.com',
      headers: { Authorization: '{env:TOKEN}' },
      disabled: true,
    })
    expect(form.tab).toBe('standard')

    expect(mcpDefinitionFromForm(form)).toEqual({
      ok: true,
      definition: {
        type: 'remote',
        url: 'https://mcp.example.com',
        headers: { Authorization: '{env:TOKEN}' },
      },
    })

    const advanced = mcpDefinitionFromForm({ ...form, tab: 'advanced' })
    expect(advanced.ok).toBe(true)
    if (advanced.ok) expect(advanced.definition.disabled).toBe(true)
  })

  it('un servidor local sin datos empieza con una fila de cabecera vacía', () => {
    const form = mcpFormFromDefinition('files', {
      type: 'local',
      command: ['python', 'server.py'],
    })

    expect(form.headers).toEqual([{ name: '', value: '' }])
  })

  it('el prefill de avanzado sale de lo estándar y respeta un texto existente', () => {
    const form = {
      ...REMOTE_STANDARD,
      headers: [{ name: 'X-Key', value: '{env:KEY}' }],
    }

    expect(JSON.parse(mcpAdvancedPrefill(form))).toEqual({
      type: 'remote',
      url: 'https://mcp.example.com',
      headers: { 'X-Key': '{env:KEY}' },
    })

    const existing = '{"type":"local","command":["x"]}'
    expect(mcpAdvancedPrefill({ ...form, advanced: existing })).toBe(existing)
    expect(mcpAdvancedPrefill({ ...REMOTE_STANDARD, url: '' })).toBe('')
  })
})
