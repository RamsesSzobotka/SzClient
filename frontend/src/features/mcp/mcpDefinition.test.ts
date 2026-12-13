import assert from 'node:assert/strict'
import test from 'node:test'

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

test('la pestaña estándar divide el comando en argv y recorta el directorio', () => {
  const result = mcpDefinitionFromForm({
    ...EMPTY_MCP_FORM,
    name: 'files',
    command: '  python   server.py ',
    cwd: ' /tmp/ws ',
  })

  assert.deepEqual(result, {
    ok: true,
    definition: { type: 'local', command: ['python', 'server.py'], cwd: '/tmp/ws' },
  })
})

test('un servidor remoto exige URL en la pestaña estándar', () => {
  const result = mcpDefinitionFromForm({ ...REMOTE_STANDARD, url: '   ' })

  assert.equal(result.ok, false)
})

test('las cabeceras estándar aceptan valores reales y las filas vacías se ignoran', () => {
  const result = mcpDefinitionFromForm({
    ...REMOTE_STANDARD,
    headers: [
      { name: ' MCP_API_KEY ', value: ' Bearer sk-real ' },
      { name: '', value: '' },
      { name: '  ', value: ' ' },
    ],
  })

  assert.deepEqual(result, {
    ok: true,
    definition: {
      type: 'remote',
      url: 'https://mcp.example.com',
      headers: { MCP_API_KEY: 'Bearer sk-real' },
    },
  })
})

test('sin filas útiles las cabeceras quedan vacías', () => {
  const result = mcpDefinitionFromForm({
    ...REMOTE_STANDARD,
    headers: [{ name: '', value: '' }],
  })

  assert.deepEqual(result, {
    ok: true,
    definition: { type: 'remote', url: 'https://mcp.example.com', headers: {} },
  })
})

test('una fila a medias, un nombre vacío o duplicados devuelven error', () => {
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

  assert.equal(partial.ok, false)
  if (!partial.ok) assert.match(partial.error, /cabecera/i)
  assert.equal(noName.ok, false)
  if (!noName.ok) assert.match(noName.error, /cabecera/i)
  assert.equal(duplicate.ok, false)
  if (!duplicate.ok) assert.match(duplicate.error, /duplicad/i)
})

test('la pestaña avanzada acepta un remoto con secretos literales', () => {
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

  assert.deepEqual(result, {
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

test('la pestaña avanzada usa el JSON completo de un local', () => {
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

  assert.deepEqual(result, {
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

test('la pestaña activa decide qué se guarda', () => {
  const form = {
    ...REMOTE_STANDARD,
    headers: [{ name: 'X-Key', value: '{env:KEY}' }],
    advanced: '{"type":"remote","url":"https://otro.example.com","disabled":true}',
  }

  assert.deepEqual(mcpDefinitionFromForm({ ...form, tab: 'standard' }), {
    ok: true,
    definition: {
      type: 'remote',
      url: 'https://mcp.example.com',
      headers: { 'X-Key': '{env:KEY}' },
    },
  })
  assert.deepEqual(mcpDefinitionFromForm({ ...form, tab: 'advanced' }), {
    ok: true,
    definition: { type: 'remote', url: 'https://otro.example.com', disabled: true },
  })
})

test('un JSON avanzado vacío, inválido o que no es objeto devuelve error', () => {
  for (const advanced of ['', '{"type":', '[1, 2]']) {
    const result = mcpDefinitionFromForm({ ...EMPTY_MCP_FORM, tab: 'advanced', advanced })
    assert.equal(result.ok, false)
  }
})

test('editar un servidor llena filas y JSON avanzado con la definición completa', () => {
  const form = mcpFormFromDefinition('remoto', {
    type: 'remote',
    url: 'https://mcp.example.com',
    headers: { Authorization: '{env:TOKEN}' },
    disabled: true,
  })

  assert.deepEqual(form.headers, [{ name: 'Authorization', value: '{env:TOKEN}' }])
  assert.deepEqual(JSON.parse(form.advanced), {
    type: 'remote',
    url: 'https://mcp.example.com',
    headers: { Authorization: '{env:TOKEN}' },
    disabled: true,
  })
  assert.equal(form.tab, 'standard')

  assert.deepEqual(mcpDefinitionFromForm(form), {
    ok: true,
    definition: {
      type: 'remote',
      url: 'https://mcp.example.com',
      headers: { Authorization: '{env:TOKEN}' },
    },
  })

  const advanced = mcpDefinitionFromForm({ ...form, tab: 'advanced' })
  assert.equal(advanced.ok, true)
  if (advanced.ok) assert.equal(advanced.definition.disabled, true)
})

test('un servidor local sin datos empieza con una fila de cabecera vacía', () => {
  const form = mcpFormFromDefinition('files', {
    type: 'local',
    command: ['python', 'server.py'],
  })

  assert.deepEqual(form.headers, [{ name: '', value: '' }])
})

test('el prefill de avanzado sale de lo estándar y respeta un texto existente', () => {
  const form = {
    ...REMOTE_STANDARD,
    headers: [{ name: 'X-Key', value: '{env:KEY}' }],
  }

  assert.deepEqual(JSON.parse(mcpAdvancedPrefill(form)), {
    type: 'remote',
    url: 'https://mcp.example.com',
    headers: { 'X-Key': '{env:KEY}' },
  })

  const existing = '{"type":"local","command":["x"]}'
  assert.equal(mcpAdvancedPrefill({ ...form, advanced: existing }), existing)
  assert.equal(mcpAdvancedPrefill({ ...REMOTE_STANDARD, url: '' }), '')
})


