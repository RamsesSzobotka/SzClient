import { useCallback, useEffect, useState, type FormEvent } from 'react'

import {
  createWorkspace,
  deleteWorkspace,
  listWorkspaces,
  reconnectWorkspace,
  revealWorkspace,
  type Workspace,
} from '../../api/workspaces'
import FolderPicker from './FolderPicker'

function errorMessage(error: unknown): string {
  return error instanceof Error
    ? error.message
    : 'Ocurrió un error inesperado. Inténtalo de nuevo.'
}

function lastSegment(path: string): string {
  const clean = path.replace(/[\\/]+$/, '')
  return clean.split(/[\\/]/).pop() ?? clean
}

export default function WorkspaceSettings() {
  const [workspaces, setWorkspaces] = useState<Workspace[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [formOpen, setFormOpen] = useState(false)
  const [pickerOpen, setPickerOpen] = useState(false)
  const [name, setName] = useState('')
  const [path, setPath] = useState('')
  const [createMissing, setCreateMissing] = useState(false)
  const [saving, setSaving] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const [reconnectId, setReconnectId] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    try {
      setWorkspaces(await listWorkspaces())
      setError(null)
    } catch (loadError) {
      setError(errorMessage(loadError))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    let active = true
    void listWorkspaces()
      .then((loadedWorkspaces) => {
        if (!active) return
        setWorkspaces(loadedWorkspaces)
        setError(null)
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

  function startNewWorkspace() {
    setFormOpen(true)
    setPickerOpen(false)
    setReconnectId(null)
    setName('')
    setPath('')
    setCreateMissing(false)
    setFormError(null)
  }

  function cancelForm() {
    setFormOpen(false)
    setPickerOpen(false)
    setFormError(null)
  }

  function handlePick(selectedPath: string, create: boolean) {
    setPath(selectedPath)
    setCreateMissing(create)
    setPickerOpen(false)
    setName((current) => (current.trim() ? current : lastSegment(selectedPath)))
  }

  async function saveWorkspace(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const trimmedName = name.trim()
    if (!trimmedName || !path) return

    setSaving(true)
    setFormError(null)
    try {
      await createWorkspace(trimmedName, path, { createMissing })
      cancelForm()
      await refresh()
    } catch (saveError) {
      setFormError(errorMessage(saveError))
    } finally {
      setSaving(false)
    }
  }

  async function reveal(workspace: Workspace) {
    setBusyId(workspace.id)
    setError(null)
    try {
      await revealWorkspace(workspace.id)
    } catch (revealError) {
      setError(errorMessage(revealError))
    } finally {
      setBusyId(null)
    }
  }

  async function reconnect(workspace: Workspace, newPath: string) {
    setReconnectId(null)
    setBusyId(workspace.id)
    setError(null)
    try {
      await reconnectWorkspace(workspace.id, newPath)
      await refresh()
    } catch (reconnectError) {
      setError(errorMessage(reconnectError))
    } finally {
      setBusyId(null)
    }
  }

  async function remove(workspace: Workspace) {
    if (
      !window.confirm(
        `¿Eliminar el workspace «${workspace.name}»? Solo se quita el registro; los archivos de la carpeta no se borran.`,
      )
    ) {
      return
    }

    setBusyId(workspace.id)
    setError(null)
    try {
      await deleteWorkspace(workspace.id)
      await refresh()
    } catch (deleteError) {
      setError(errorMessage(deleteError))
    } finally {
      setBusyId(null)
    }
  }

  const actionsDisabled = saving || busyId !== null

  return (
    <section aria-labelledby="workspaces-title" className="grid content-start gap-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold" id="workspaces-title">
            Workspaces
          </h3>
          <p className="mt-2 text-sm leading-relaxed text-muted">
            Registra carpetas del equipo para asociarlas a una conversación desde la cabecera del
            chat.
          </p>
        </div>
        <button
          className="shrink-0 rounded-[var(--radio-s)] border border-line bg-surface-raised px-3 py-2 text-xs text-muted transition-colors hover:bg-surface-hover hover:text-text disabled:opacity-50"
          disabled={formOpen || saving}
          onClick={startNewWorkspace}
          type="button"
        >
          Nuevo workspace
        </button>
      </div>

      {formOpen && (
        <form
          className="grid gap-3 rounded-[var(--radio)] border border-line bg-bg p-4"
          onSubmit={(event) => void saveWorkspace(event)}
        >
          <label className="grid gap-1 text-xs font-medium text-text">
            Nombre
            <input
              autoComplete="off"
              className="h-9 rounded-[var(--radio-s)] border border-line bg-surface px-3 text-sm text-text outline-none focus:border-accent"
              onChange={(event) => setName(event.target.value)}
              placeholder="Mi proyecto"
              value={name}
            />
          </label>

          <div className="grid gap-1 text-xs font-medium text-text">
            <span>Carpeta</span>
            <div className="flex items-center gap-2">
              <input
                className="h-9 min-w-0 flex-1 rounded-[var(--radio-s)] border border-line bg-surface px-3 font-mono text-[11px] text-muted outline-none"
                placeholder="Sin carpeta elegida"
                readOnly
                value={path}
              />
              <button
                className="h-9 shrink-0 rounded-[var(--radio-s)] border border-line px-3 text-xs text-muted transition-colors hover:bg-surface-hover hover:text-text disabled:opacity-50"
                disabled={saving}
                onClick={() => setPickerOpen(true)}
                type="button"
              >
                Elegir carpeta
              </button>
            </div>
          </div>

          {pickerOpen && (
            <FolderPicker
              initialPath={path || undefined}
              onSelect={handlePick}
              onCancel={() => setPickerOpen(false)}
            />
          )}

          {formError && (
            <p className="text-xs text-danger" role="alert">
              {formError}
            </p>
          )}

          <div className="flex flex-wrap gap-2">
            <button
              className="rounded-[var(--radio-s)] bg-accent px-3 py-2 text-xs font-semibold text-send-text transition-colors hover:bg-send-hover disabled:cursor-not-allowed disabled:opacity-50"
              disabled={saving || !name.trim() || !path}
              type="submit"
            >
              {saving ? 'Guardando…' : 'Guardar workspace'}
            </button>
            <button
              className="rounded-[var(--radio-s)] border border-line px-3 py-2 text-xs text-muted transition-colors hover:bg-surface-hover hover:text-text disabled:opacity-50"
              disabled={saving}
              onClick={cancelForm}
              type="button"
            >
              Cancelar
            </button>
          </div>
        </form>
      )}

      {error && (
        <p className="rounded-[var(--radio-s)] border border-danger/40 bg-toast-error-bg px-3 py-2 text-xs text-toast-error-text" role="alert">
          {error}
        </p>
      )}

      {loading ? (
        <p className="text-sm text-muted" role="status">
          Cargando workspaces…
        </p>
      ) : workspaces.length === 0 ? (
        <p className="text-sm text-muted">
          No hay workspaces todavía. Crea uno para asociarlo a tus conversaciones.
        </p>
      ) : (
        <ul className="grid content-start gap-2">
          {workspaces.map((workspace) => (
            <li
              className="rounded-[var(--radio)] border border-line bg-bg p-3"
              key={workspace.id}
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium text-text">{workspace.name}</p>
                  <p
                    className="mt-1 truncate font-mono text-[11px] text-muted"
                    title={workspace.path}
                  >
                    {workspace.path}
                  </p>
                  <p
                    className={`mt-1 text-xs ${workspace.available ? 'text-accent-strong' : 'text-warn'}`}
                  >
                    {workspace.available ? 'Disponible' : 'No disponible'}
                  </p>
                </div>
                <div className="flex shrink-0 flex-wrap gap-2">
                  <button
                    className="h-8 rounded-[var(--radio-s)] border border-line px-2 text-xs text-muted transition-colors hover:bg-surface-hover hover:text-text disabled:cursor-not-allowed disabled:opacity-50"
                    disabled={!workspace.available || actionsDisabled}
                    onClick={() => void reveal(workspace)}
                    type="button"
                  >
                    Abrir carpeta
                  </button>
                  <button
                    className="h-8 rounded-[var(--radio-s)] border border-line px-2 text-xs text-muted transition-colors hover:bg-surface-hover hover:text-text disabled:cursor-not-allowed disabled:opacity-50"
                    disabled={actionsDisabled}
                    onClick={() =>
                      setReconnectId((current) =>
                        current === workspace.id ? null : workspace.id,
                      )
                    }
                    type="button"
                  >
                    Reconectar
                  </button>
                  <button
                    className="h-8 rounded-[var(--radio-s)] border border-danger/50 px-2 text-xs text-danger transition-colors hover:bg-toast-error-bg disabled:cursor-not-allowed disabled:opacity-50"
                    disabled={actionsDisabled}
                    onClick={() => void remove(workspace)}
                    type="button"
                  >
                    Eliminar
                  </button>
                </div>
              </div>

              {reconnectId === workspace.id && (
                <div className="mt-3">
                  <FolderPicker
                    initialPath={workspace.path}
                    onCancel={() => setReconnectId(null)}
                    onSelect={(selectedPath) => void reconnect(workspace, selectedPath)}
                  />
                </div>
              )}
            </li>
          ))}
        </ul>
      )}

      <p className="text-xs leading-relaxed text-muted">
        Eliminar un workspace solo quita el registro: no borra los archivos de la carpeta.
      </p>
    </section>
  )
}
