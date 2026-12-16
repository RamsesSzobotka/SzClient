import { useEffect, useState } from 'react'

import {
  createMcpServer,
  deleteMcpServer,
  listMcpServers,
  testMcpServer,
  updateMcpServer,
} from '../../api/mcp'
import type { McpServerDefinition, McpServerStatus } from '../../types/Mcp'
import {
  EMPTY_MCP_FORM,
  mcpAdvancedPrefill,
  mcpDefinitionFromForm,
  mcpFormFromDefinition,
  type McpFormTab,
  type McpServerFormValue,
} from './mcpDefinition'

type ViewMode = 'list' | 'form' | 'detail'

const STATUS_LABELS: Record<McpServerStatus, string> = {
  connected: 'Conectado',
  connecting: 'Conectando…',
  disabled: 'Deshabilitado',
  error: 'Error',
}

const STATUS_TEXT: Record<McpServerStatus, string> = {
  connected: 'text-accent-strong',
  connecting: 'text-warn',
  disabled: 'text-muted',
  error: 'text-danger',
}

const STATUS_DOT: Record<McpServerStatus, string> = {
  connected: 'bg-accent-strong',
  connecting: 'bg-warn',
  disabled: 'bg-muted',
  error: 'bg-danger',
}

const PRIMARY_BUTTON =
  'inline-flex w-fit items-center gap-1.5 rounded-[var(--radio-s)] bg-accent px-3 py-2 text-xs font-semibold text-send-text transition-colors hover:bg-send-hover disabled:cursor-not-allowed disabled:opacity-60'
const GHOST_BUTTON =
  'inline-flex w-fit items-center gap-1.5 rounded-[var(--radio-s)] border border-line px-3 py-2 text-xs text-muted transition-colors hover:bg-surface-hover hover:text-text disabled:cursor-not-allowed disabled:opacity-60'
const DANGER_BUTTON =
  'inline-flex w-fit items-center gap-1.5 rounded-[var(--radio-s)] bg-danger px-3 py-2 text-xs font-semibold text-bg transition-colors hover:bg-danger/90 disabled:cursor-not-allowed disabled:opacity-60'
const ICON_BUTTON =
  'grid h-7 w-7 shrink-0 place-items-center rounded-[var(--radio-s)] border border-line text-muted transition-colors hover:bg-surface-hover hover:text-text disabled:cursor-not-allowed disabled:opacity-50'
const PRIMARY_ICON_BUTTON =
  'grid h-8 w-8 shrink-0 place-items-center rounded-[var(--radio-s)] bg-accent text-send-text transition-colors hover:bg-send-hover disabled:cursor-not-allowed disabled:opacity-60'
const INPUT =
  'w-full rounded-[var(--radio-s)] border border-line bg-surface-raised px-2.5 py-1.5 text-sm text-text focus:border-accent'
const FIELD_LABEL = 'grid gap-1 text-xs text-muted'
const ALERT_BOX =
  'break-words rounded-[var(--radio-s)] border border-danger/40 bg-toast-error-bg px-3 py-2 text-xs leading-snug text-toast-error-text'
const SECTION_LABEL =
  'text-[10px] font-bold uppercase tracking-[0.12em] text-muted'

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : 'Ocurrió un error inesperado.'
}

function transportLabel(server: McpServerDefinition): string {
  return server.server.type === 'local' ? 'Local · stdio' : 'Remoto · HTTP'
}

function toolsLabel(count: number): string {
  return count === 1 ? '1 herramienta' : `${count} herramientas`
}

export default function McpSettings() {
  const [servers, setServers] = useState<McpServerDefinition[]>([])
  const [selectedName, setSelectedName] = useState<string | null>(null)
  const [viewMode, setViewMode] = useState<ViewMode>('list')
  const [form, setForm] = useState<McpServerFormValue>(EMPTY_MCP_FORM)
  const [deleteConfirm, setDeleteConfirm] = useState(false)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [testing, setTesting] = useState(false)
  const [testFeedback, setTestFeedback] = useState<{ ok: boolean; message: string } | null>(
    null,
  )
  const [error, setError] = useState('')

  const selectedServer = servers.find((server) => server.name === selectedName) ?? null
  const editing = viewMode === 'form' && selectedName !== null

  useEffect(() => {
    let active = true
    listMcpServers()
      .then((loadedServers) => {
        if (!active) return
        setServers(loadedServers)
        setSelectedName(loadedServers[0]?.name ?? null)
      })
      .catch((loadError: unknown) => {
        if (active) setError(errorMessage(loadError))
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  function patchForm(patch: Partial<McpServerFormValue>) {
    setForm((current) => ({ ...current, ...patch }))
  }

  function startCreate() {
    setViewMode('form')
    setSelectedName(null)
    setForm(EMPTY_MCP_FORM)
    setDeleteConfirm(false)
    setTestFeedback(null)
    setError('')
  }

  function startEdit(server: McpServerDefinition) {
    setViewMode('form')
    setSelectedName(server.name)
    setForm(mcpFormFromDefinition(server.name, server.server))
    setDeleteConfirm(false)
    setTestFeedback(null)
    setError('')
  }

  function selectServer(server: McpServerDefinition) {
    setViewMode('detail')
    setSelectedName(server.name)
    setDeleteConfirm(false)
    setTestFeedback(null)
    setError('')
  }

  function goBackToList() {
    setViewMode('list')
    setTestFeedback(null)
    setError('')
    if (!selectedName) setSelectedName(servers[0]?.name ?? null)
  }

  function switchTab(tab: McpFormTab) {
    setTestFeedback(null)
    if (tab === 'advanced') {
      patchForm({ advanced: mcpAdvancedPrefill(form) })
    }
    patchForm({ tab })
  }

  function patchHeaderRow(index: number, patch: { name?: string; value?: string }) {
    setForm((current) => ({
      ...current,
      headers: current.headers.map((row, position) =>
        position === index ? { ...row, ...patch } : row,
      ),
    }))
  }

  function addHeaderRow() {
    setForm((current) => ({
      ...current,
      headers: [...current.headers, { name: '', value: '' }],
    }))
  }

  function removeHeaderRow(index: number) {
    setForm((current) => ({
      ...current,
      headers: current.headers.filter((_, position) => position !== index),
    }))
  }

  async function testConnection() {
    setError('')
    setTestFeedback(null)

    const name = form.name.trim()
    if (!name) {
      setError('Escribe un nombre para el servidor.')
      return
    }

    const result = mcpDefinitionFromForm(form)
    if (!result.ok) {
      setError(result.error)
      return
    }

    setTesting(true)
    setTestFeedback({ ok: true, message: 'Conectando…' })
    try {
      const response = await testMcpServer(name, result.definition)
      setTestFeedback({
        ok: response.ok,
        message: response.ok
          ? `Conexión correcta: ${response.tools.length} herramienta(s)`
          : response.error ?? 'No se pudo conectar.',
      })
    } catch (testError) {
      setTestFeedback({ ok: false, message: errorMessage(testError) })
    } finally {
      setTesting(false)
    }
  }

  async function saveServer(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')

    const name = form.name.trim()
    if (!editing && !name) {
      setError('Escribe un nombre para el servidor.')
      return
    }

    const result = mcpDefinitionFromForm(form)
    if (!result.ok) {
      setError(result.error)
      return
    }

    setSaving(true)
    try {
      const saved =
        editing && selectedName
          ? await updateMcpServer(selectedName, result.definition)
          : await createMcpServer(name, result.definition)
      setServers(await listMcpServers())
      setSelectedName(saved.name)
      setViewMode('detail')
      setTestFeedback(null)
    } catch (saveError) {
      setError(errorMessage(saveError))
    } finally {
      setSaving(false)
    }
  }

  async function removeServer() {
    if (!selectedName) return

    setSaving(true)
    setError('')
    try {
      await deleteMcpServer(selectedName)
      const loadedServers = await listMcpServers()
      setServers(loadedServers)
      setSelectedName(loadedServers[0]?.name ?? null)
      setDeleteConfirm(false)
      setViewMode('list')
    } catch (deleteError) {
      setError(errorMessage(deleteError))
    } finally {
      setSaving(false)
    }
  }

  if (loading) {
    return (
      <section aria-labelledby="mcp-title" className="grid content-start gap-4">
        <h3 className="text-sm font-semibold" id="mcp-title">
          Servidores MCP
        </h3>
        <p className="text-sm text-muted" role="status">
          Cargando servidores…
        </p>
      </section>
    )
  }

  return (
    <section aria-labelledby="mcp-title" className="grid content-start gap-4">
      {viewMode === 'list' && (
        <>
          <header className="flex items-start justify-between gap-3">
            <div className="min-w-0">
              <h3 className="text-sm font-semibold" id="mcp-title">
                Servidores MCP
              </h3>
              <p className="mt-1 text-[11px] leading-snug text-muted">
                Los agentes principales con todas las herramientas usan todos los servidores
                conectados.
              </p>
            </div>
            {servers.length > 0 && (
              <button
                aria-label="Añadir servidor"
                className={PRIMARY_ICON_BUTTON}
                onClick={startCreate}
                title="Añadir servidor"
                type="button"
              >
                <PlusIcon className="h-4 w-4" />
              </button>
            )}
          </header>

          {error && (
            <p className={ALERT_BOX} role="alert">
              {error}
            </p>
          )}

          <div className="grid min-w-0 content-start gap-1.5">
            {servers.length === 0 ? (
              <div className="grid content-start gap-3 rounded-[var(--radio)] border border-line bg-bg p-4">
                <p className="text-sm leading-relaxed text-muted">
                  Aún no hay servidores MCP. Conecta uno para que los agentes usen sus herramientas.
                </p>
                <button className={PRIMARY_BUTTON} onClick={startCreate} type="button">
                  <PlusIcon className="h-3.5 w-3.5" />
                  Conectar
                </button>
              </div>
            ) : (
              servers.map((server) => (
                <button
                  className="w-full min-w-0 rounded-[var(--radio-s)] border border-line bg-surface-raised px-2.5 py-2 text-left transition-colors hover:bg-surface-hover"
                  key={server.name}
                  onClick={() => selectServer(server)}
                  type="button"
                >
                  <span className="flex min-w-0 items-center gap-1.5">
                    <span
                      aria-hidden="true"
                      className={`h-1.5 w-1.5 shrink-0 rounded-full ${STATUS_DOT[server.status]}`}
                    />
                    <span className="truncate text-xs font-medium text-text">{server.name}</span>
                  </span>
                  <span className="mt-0.5 block truncate pl-3 text-[11px] text-muted">
                    {transportLabel(server)} ·{' '}
                    <span className={STATUS_TEXT[server.status]}>
                      {STATUS_LABELS[server.status]}
                    </span>
                  </span>
                  {server.status === 'connected' && (
                    <span className="mt-0.5 block truncate pl-3 text-[11px] text-muted">
                      {toolsLabel(server.tools.length)}
                    </span>
                  )}
                  {server.error && (
                    <span className="mt-0.5 block truncate pl-3 text-[11px] text-danger">
                      {server.error}
                    </span>
                  )}
                </button>
              ))
            )}
          </div>
        </>
      )}

      {viewMode === 'form' && (
        <form aria-busy={saving} className="grid content-start gap-3" onSubmit={saveServer}>
          <header className="flex items-center justify-between">
            <h4 className="text-sm font-semibold">
              {editing ? 'Editar servidor' : 'Conectar servidor'}
            </h4>
            <button
              aria-label="Volver"
              className={ICON_BUTTON}
              disabled={saving || testing}
              onClick={goBackToList}
              title="Volver"
              type="button"
            >
              <BackIcon className="h-3.5 w-3.5" />
            </button>
          </header>

          {error && (
            <p className={ALERT_BOX} role="alert">
              {error}
            </p>
          )}

          <label className={FIELD_LABEL}>
            Nombre
            <input
              autoComplete="off"
              className={`${INPUT} ${editing ? 'bg-surface text-muted' : ''}`}
              disabled={saving}
              onChange={(event) => patchForm({ name: event.target.value })}
              readOnly={editing}
              value={form.name}
            />
          </label>
          {editing && (
            <p className="-mt-1 text-[11px] text-muted">El nombre no se puede cambiar.</p>
          )}

          <div
            aria-label="Pestaña del formulario"
            className="flex overflow-hidden rounded-[var(--radio-s)] border border-line"
            role="tablist"
          >
            <button
              aria-selected={form.tab === 'standard'}
              className="flex-1 border-r border-line px-2 py-1.5 text-xs text-muted transition-colors hover:bg-surface-hover aria-selected:bg-accent/10 aria-selected:text-accent"
              onClick={() => switchTab('standard')}
              role="tab"
              type="button"
            >
              Estándar
            </button>
            <button
              aria-selected={form.tab === 'advanced'}
              className="flex-1 px-2 py-1.5 text-xs text-muted transition-colors hover:bg-surface-hover aria-selected:bg-accent/10 aria-selected:text-accent"
              onClick={() => switchTab('advanced')}
              role="tab"
              type="button"
            >
              Avanzado
            </button>
          </div>

          {form.tab === 'standard' ? (
            <>
              <div className="grid gap-1">
                <span className="text-xs text-muted" id="mcp-type-label">
                  Tipo
                </span>
                <div
                  aria-labelledby="mcp-type-label"
                  className="flex overflow-hidden rounded-[var(--radio-s)] border border-line"
                  role="group"
                >
                  <button
                    aria-pressed={form.type === 'local'}
                    className="flex-1 border-r border-line px-2 py-1.5 text-xs text-muted transition-colors hover:bg-surface-hover aria-pressed:bg-accent/10 aria-pressed:text-accent"
                    disabled={saving}
                    onClick={() => patchForm({ type: 'local' })}
                    type="button"
                  >
                    Local (stdio)
                  </button>
                  <button
                    aria-pressed={form.type === 'remote'}
                    className="flex-1 px-2 py-1.5 text-xs text-muted transition-colors hover:bg-surface-hover aria-pressed:bg-accent/10 aria-pressed:text-accent"
                    disabled={saving}
                    onClick={() => patchForm({ type: 'remote' })}
                    type="button"
                  >
                    Remoto (HTTP)
                  </button>
                </div>
              </div>

              {form.type === 'local' ? (
                <>
                  <label className={FIELD_LABEL}>
                    Comando
                    <input
                      autoComplete="off"
                      className={`${INPUT} font-mono`}
                      disabled={saving}
                      onChange={(event) => patchForm({ command: event.target.value })}
                      placeholder="python server.py"
                      spellCheck={false}
                      value={form.command}
                    />
                    <span className="text-[11px] leading-snug text-muted">
                      Se separa por espacios: cada palabra es un argumento.
                    </span>
                  </label>
                  <label className={FIELD_LABEL}>
                    Directorio de trabajo (opcional)
                    <input
                      autoComplete="off"
                      className={`${INPUT} font-mono`}
                      disabled={saving}
                      onChange={(event) => patchForm({ cwd: event.target.value })}
                      placeholder="/ruta/al/servidor"
                      spellCheck={false}
                      value={form.cwd}
                    />
                  </label>
                </>
              ) : (
                <>
                  <label className={FIELD_LABEL}>
                    URL
                    <input
                      autoComplete="off"
                      className={`${INPUT} font-mono`}
                      disabled={saving}
                      onChange={(event) => patchForm({ url: event.target.value })}
                      placeholder="https://mcp.ejemplo.com"
                      spellCheck={false}
                      value={form.url}
                    />
                  </label>
                  <div className="grid gap-1.5">
                    <span className="text-xs text-muted">Cabeceras (opcional)</span>
                    {form.headers.map((row, index) => (
                      <div className="flex gap-1.5" key={index}>
                        <input
                          aria-label={`Nombre de la cabecera ${index + 1}`}
                          autoComplete="off"
                          className={`${INPUT} min-w-0 font-mono`}
                          disabled={saving}
                          onChange={(event) =>
                            patchHeaderRow(index, { name: event.target.value })
                          }
                          placeholder="MCP_API_KEY"
                          spellCheck={false}
                          value={row.name}
                        />
                        <input
                          aria-label={`Valor de la cabecera ${index + 1}`}
                          autoComplete="off"
                          className={`${INPUT} min-w-0 font-mono`}
                          disabled={saving}
                          onChange={(event) =>
                            patchHeaderRow(index, { value: event.target.value })
                          }
                          placeholder="Bearer tu-api-key"
                          spellCheck={false}
                          value={row.value}
                        />
                        <button
                          aria-label="Quitar cabecera"
                          className={ICON_BUTTON}
                          disabled={saving}
                          onClick={() => removeHeaderRow(index)}
                          title="Quitar cabecera"
                          type="button"
                        >
                          <TrashIcon className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    ))}
                    <button
                      aria-label="Añadir cabecera"
                      className={ICON_BUTTON}
                      disabled={saving}
                      onClick={addHeaderRow}
                      title="Añadir cabecera"
                      type="button"
                    >
                      <PlusIcon className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </>
              )}
            </>
          ) : (
            <div className="grid gap-1" role="tabpanel">
              <textarea
                className="min-h-48 w-full resize-y rounded-[var(--radio-s)] border border-line bg-pre-bg p-2 font-mono text-[11px] text-pre-text focus:border-accent"
                disabled={saving}
                onChange={(event) => patchForm({ advanced: event.target.value })}
                placeholder={'{\n  "type": "remote",\n  "url": "https://mcp.ejemplo.com"\n}'}
                spellCheck={false}
                value={form.advanced}
              />
            </div>
          )}

          <div className="flex flex-wrap gap-2">
            <button className={PRIMARY_BUTTON} disabled={saving || testing} type="submit">
              {saving ? 'Guardando…' : editing ? 'Guardar cambios' : 'Guardar'}
            </button>
            <button
              aria-label="Probar conexión"
              className={`${ICON_BUTTON} h-8 w-8 hover:border-accent/60 hover:text-accent`}
              disabled={saving || testing}
              onClick={() => void testConnection()}
              title="Probar conexión"
              type="button"
            >
              <PlugIcon className="h-4 w-4" />
            </button>
            <button
              aria-label="Cancelar"
              className={`${ICON_BUTTON} h-8 w-8`}
              disabled={saving || testing}
              onClick={goBackToList}
              title="Cancelar"
              type="button"
            >
              <XIcon className="h-4 w-4" />
            </button>
          </div>

          {testFeedback && (
            <p
              className={`text-[11px] leading-snug ${
                testFeedback.ok ? 'text-accent-strong' : 'text-danger'
              }`}
              role="status"
            >
              {testFeedback.message}
            </p>
          )}
        </form>
      )}

      {viewMode === 'detail' && selectedServer && (
        <div className="grid min-w-0 content-start gap-3">
          <header className="flex items-start justify-between gap-2">
            <div className="min-w-0">
              <h4 className="break-words text-sm font-semibold">{selectedServer.name}</h4>
              <p className="mt-1 text-[11px] text-muted">
                {transportLabel(selectedServer)} ·{' '}
                <span className={STATUS_TEXT[selectedServer.status]}>
                  {STATUS_LABELS[selectedServer.status]}
                </span>
                {selectedServer.status === 'connected' &&
                  ` · ${toolsLabel(selectedServer.tools.length)}`}
              </p>
            </div>
            <div className="flex shrink-0 gap-1">
              <button
                aria-label="Editar servidor"
                className={ICON_BUTTON}
                disabled={saving}
                onClick={() => startEdit(selectedServer)}
                title="Editar servidor"
                type="button"
              >
                <PencilIcon className="h-3.5 w-3.5" />
              </button>
              <button
                aria-label="Eliminar servidor"
                className={`${ICON_BUTTON} hover:border-danger/50 hover:text-danger`}
                disabled={saving}
                onClick={() => setDeleteConfirm(true)}
                title="Eliminar servidor"
                type="button"
              >
                <TrashIcon className="h-3.5 w-3.5" />
              </button>
              <button
                aria-label="Volver"
                className={ICON_BUTTON}
                disabled={saving}
                onClick={goBackToList}
                title="Volver"
                type="button"
              >
                <BackIcon className="h-3.5 w-3.5" />
              </button>
            </div>
          </header>

          {selectedServer.error && (
            <p className={ALERT_BOX} role="alert">
              {selectedServer.error}
            </p>
          )}

          {deleteConfirm && (
            <div className="grid gap-2 rounded-[var(--radio-s)] border border-danger/40 bg-toast-error-bg p-3">
              <p className="text-xs leading-snug text-toast-error-text">
                ¿Eliminar «{selectedServer.name}»? Esta acción no se puede deshacer.
              </p>
              <div className="flex flex-wrap gap-2">
                <button
                  autoFocus
                  className={DANGER_BUTTON}
                  disabled={saving}
                  onClick={() => void removeServer()}
                  type="button"
                >
                  {saving ? 'Eliminando…' : 'Eliminar'}
                </button>
                <button
                  className={GHOST_BUTTON}
                  disabled={saving}
                  onClick={() => setDeleteConfirm(false)}
                  type="button"
                >
                  Cancelar
                </button>
              </div>
            </div>
          )}

          <p className="break-all rounded-[var(--radio-s)] border border-line bg-pre-bg px-2 py-1.5 font-mono text-[11px] text-pre-text">
            {selectedServer.server.type === 'local'
              ? selectedServer.server.command.join(' ')
              : selectedServer.server.url}
          </p>
          {selectedServer.server.type === 'local' && selectedServer.server.cwd && (
            <p className="break-all text-[11px] text-muted">
              Directorio: <span className="font-mono">{selectedServer.server.cwd}</span>
            </p>
          )}
          {selectedServer.server.type === 'remote' &&
            Object.keys(selectedServer.server.headers ?? {}).length > 0 && (
              <p className="break-all text-[11px] text-muted">
                Cabeceras:{' '}
                <span className="font-mono">
                  {Object.keys(selectedServer.server.headers ?? {}).join(', ')}
                </span>
              </p>
            )}

          <section aria-labelledby="mcp-tools-title" className="grid gap-1.5">
            <h5 className={SECTION_LABEL} id="mcp-tools-title">
              Herramientas
            </h5>
            {selectedServer.tools.length > 0 ? (
              <ul className="grid gap-1.5">
                {selectedServer.tools.map((tool) => (
                  <li
                    className="min-w-0 rounded-[var(--radio-s)] border border-line bg-surface-raised px-2.5 py-2"
                    key={tool.name}
                  >
                    <span className="block truncate font-mono text-[11px] text-accent">
                      {tool.name}
                    </span>
                    {tool.description && (
                      <span className="mt-0.5 block text-[11px] leading-snug text-muted">
                        {tool.description}
                      </span>
                    )}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-xs leading-snug text-muted">
                {selectedServer.status === 'connected'
                  ? 'El servidor no expone herramientas.'
                  : 'Las herramientas aparecen cuando el servidor está conectado.'}
              </p>
            )}
          </section>
        </div>
      )}
    </section>
  )
}

function PlusIcon({ className = 'h-4 w-4' }: { className?: string }) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      fill="none"
      stroke="currentColor"
      strokeLinecap="round"
      strokeLinejoin="round"
      strokeWidth="2"
      viewBox="0 0 24 24"
    >
      <path d="M12 5v14M5 12h14" />
    </svg>
  )
}

function BackIcon({ className = 'h-4 w-4' }: { className?: string }) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      fill="none"
      stroke="currentColor"
      strokeLinecap="round"
      strokeLinejoin="round"
      strokeWidth="2"
      viewBox="0 0 24 24"
    >
      <path d="M19 12H5M12 19l-7-7 7-7" />
    </svg>
  )
}

function PencilIcon({ className = 'h-4 w-4' }: { className?: string }) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      fill="none"
      stroke="currentColor"
      strokeLinecap="round"
      strokeLinejoin="round"
      strokeWidth="2"
      viewBox="0 0 24 24"
    >
      <path d="M12 20h9M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4Z" />
    </svg>
  )
}

function TrashIcon({ className = 'h-4 w-4' }: { className?: string }) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      fill="none"
      stroke="currentColor"
      strokeLinecap="round"
      strokeLinejoin="round"
      strokeWidth="2"
      viewBox="0 0 24 24"
    >
      <path d="M3 6h18M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
      <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6M10 11v6M14 11v6" />
    </svg>
  )
}

function PlugIcon({ className = 'h-4 w-4' }: { className?: string }) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      fill="none"
      stroke="currentColor"
      strokeLinecap="round"
      strokeLinejoin="round"
      strokeWidth="1.8"
      viewBox="0 0 24 24"
    >
      <path d="M12 22v-5M9 8V2M15 8V2M18 8v5a4 4 0 0 1-4 4h-4a4 4 0 0 1-4-4V8Z" />
    </svg>
  )
}

function XIcon({ className = 'h-4 w-4' }: { className?: string }) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      fill="none"
      stroke="currentColor"
      strokeLinecap="round"
      strokeLinejoin="round"
      strokeWidth="2"
      viewBox="0 0 24 24"
    >
      <path d="m6 6 12 12M18 6 6 18" />
    </svg>
  )
}
