import { useEffect, useState } from 'react'

import {
  createMcpServer,
  deleteMcpServer,
  listMcpServers,
  updateMcpServer,
} from '../../api/mcp'
import type { McpServerDefinition, McpServerStatus } from '../../types/Mcp'

const STATUS_LABELS: Record<McpServerStatus, string> = {
  connected: 'Conectado',
  connecting: 'Conectando…',
  disabled: 'Deshabilitado',
  error: 'Error',
}

const STATUS_CLASSES: Record<McpServerStatus, string> = {
  connected: 'text-accent-strong',
  connecting: 'text-warn',
  disabled: 'text-muted',
  error: 'text-danger',
}

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : 'Ocurrió un error inesperado.'
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

export default function McpSettings() {
  const [servers, setServers] = useState<McpServerDefinition[]>([])
  const [selectedName, setSelectedName] = useState<string | null>(null)
  const [name, setName] = useState('')
  const [definition, setDefinition] = useState('')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const selectedServer =
    servers.find((server) => server.name === selectedName) ?? null

  useEffect(() => {
    let active = true
    listMcpServers()
      .then((loadedServers) => {
        if (active) setServers(loadedServers)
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

  function startNewServer() {
    setSelectedName(null)
    setName('')
    setDefinition('')
    setError('')
  }

  function editServer(server: McpServerDefinition) {
    setSelectedName(server.name)
    setName(server.name)
    setDefinition(JSON.stringify(server.server, null, 2))
    setError('')
  }

  async function saveServer(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')

    let parsedDefinition: unknown
    try {
      parsedDefinition = JSON.parse(definition) as unknown
    } catch (parseError) {
      if (parseError instanceof SyntaxError) {
        setError('La definición debe contener JSON válido.')
        return
      }
      throw parseError
    }
    if (!isObject(parsedDefinition)) {
      setError('La definición del servidor debe ser un objeto JSON.')
      return
    }
    if (!name.trim()) {
      setError('Escribe un nombre para el servidor.')
      return
    }

    setSaving(true)
    try {
      const saved = selectedName
        ? await updateMcpServer(selectedName, parsedDefinition)
        : await createMcpServer(name.trim(), parsedDefinition)
      setSelectedName(saved.name)
      setName(saved.name)
      setDefinition(JSON.stringify(saved.server, null, 2))
      setServers(await listMcpServers())
    } catch (saveError) {
      setError(errorMessage(saveError))
    } finally {
      setSaving(false)
    }
  }

  async function removeServer() {
    if (!selectedName) return
    if (!window.confirm(`¿Eliminar el servidor «${selectedName}»?`)) return

    setSaving(true)
    setError('')
    try {
      await deleteMcpServer(selectedName)
      startNewServer()
      setServers(await listMcpServers())
    } catch (deleteError) {
      setError(errorMessage(deleteError))
    } finally {
      setSaving(false)
    }
  }

  return (
    <section className="grid gap-5 lg:grid-cols-[minmax(190px,0.7fr)_minmax(0,1.3fr)]">
      <div className="grid content-start gap-3">
        <div className="flex items-center justify-between gap-3">
          <h3 className="text-sm font-semibold">Servidores MCP</h3>
          <button
            className="rounded border border-line bg-surface-raised px-3 py-2 text-xs hover:bg-surface-hover"
            onClick={startNewServer}
            type="button"
          >
            Añadir
          </button>
        </div>
        {loading ? (
          <p className="text-sm text-muted">Cargando servidores…</p>
        ) : servers.length === 0 ? (
          <p className="text-sm text-muted">No hay servidores configurados.</p>
        ) : (
          <ul className="grid content-start gap-2">
            {servers.map((server) => (
              <li key={server.name}>
                <button
                  aria-pressed={selectedName === server.name}
                  className="w-full rounded border border-line bg-surface-raised p-3 text-left hover:bg-surface-hover aria-pressed:border-accent"
                  onClick={() => editServer(server)}
                  type="button"
                >
                  <span className="block text-sm font-medium">{server.name}</span>
                  <span className="mt-1 block text-xs text-muted">
                    {server.server.type === 'local' ? 'Local · stdio' : 'Remoto · HTTP'}
                    {' · '}
                    <span className={STATUS_CLASSES[server.status]}>
                      {STATUS_LABELS[server.status]}
                    </span>
                    {server.status === 'connected' &&
                      ` · ${server.tools.length} herramientas`}
                  </span>
                  {server.error && (
                    <span className="mt-1 block text-[11px] leading-snug text-danger">
                      {server.error}
                    </span>
                  )}
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>

      <form className="grid content-start gap-3" onSubmit={saveServer}>
        <label className="grid gap-1 text-xs text-muted">
          Nombre
          <input
            autoComplete="off"
            className="rounded border border-line bg-surface-raised px-3 py-2 text-sm text-text disabled:opacity-60"
            disabled={selectedName !== null}
            onChange={(event) => setName(event.target.value)}
            value={name}
          />
        </label>
        <label className="grid gap-1 text-xs text-muted">
          Definición del servidor (JSON)
          <textarea
            className="min-h-64 resize-y rounded border border-line bg-pre-bg p-3 font-mono text-xs text-pre-text"
            onChange={(event) => setDefinition(event.target.value)}
            placeholder={'{\n  "type": "local",\n  "command": ["python", "server.py"]\n}'}
            spellCheck={false}
            value={definition}
          />
        </label>
        <p className="text-xs leading-relaxed text-muted">
          Los valores sensibles deben usar referencias como <code>{'{env:MCP_TOKEN}'}</code>.
          Guarda los valores reales en el <code>.env</code> del backend.
        </p>
        {selectedServer?.error && (
          <p className="rounded border border-danger/40 bg-toast-error-bg px-3 py-2 text-xs text-toast-error-text">
            {selectedServer.error}
          </p>
        )}
        {error && (
          <p className="rounded border border-danger/40 bg-toast-error-bg px-3 py-2 text-sm text-toast-error-text">
            {error}
          </p>
        )}
        <div className="flex flex-wrap gap-2">
          <button
            className="rounded bg-accent px-3 py-2 text-xs font-semibold text-send-text hover:bg-send-hover disabled:opacity-60"
            disabled={saving || loading}
            type="submit"
          >
            {saving ? 'Guardando…' : selectedName ? 'Guardar cambios' : 'Crear servidor'}
          </button>
          {selectedName && (
            <button
              className="rounded border border-danger/50 px-3 py-2 text-xs text-danger hover:bg-toast-error-bg disabled:opacity-60"
              disabled={saving}
              onClick={() => void removeServer()}
              type="button"
            >
              Eliminar
            </button>
          )}
        </div>
      </form>
    </section>
  )
}
