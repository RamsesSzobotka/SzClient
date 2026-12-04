import { useCallback, useEffect, useState } from 'react'

import {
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

export default function WorkspaceSettings({
  onOpenWorkspace,
}: {
  onOpenWorkspace: (workspaceId: string) => void
}) {
  const [workspaces, setWorkspaces] = useState<Workspace[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [busyId, setBusyId] = useState<string | null>(null)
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
      .then((loaded) => {
        if (!active) return
        setWorkspaces(loaded)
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

  const actionsDisabled = busyId !== null

  return (
    <section aria-labelledby="workspaces-title" className="grid content-start gap-4">
      <div>
        <h3 className="text-sm font-semibold" id="workspaces-title">
          Workspaces
        </h3>
        <p className="mt-2 text-sm leading-relaxed text-muted">
          Administra las carpetas registradas y su estado. Para crear uno, elige una carpeta desde
          el selector de proyecto en la cabecera del chat.
        </p>
      </div>

      {error && (
        <p
          className="rounded-[var(--radio-s)] border border-danger/40 bg-toast-error-bg px-3 py-2 text-xs text-toast-error-text"
          role="alert"
        >
          {error}
        </p>
      )}

      {loading ? (
        <p className="text-sm text-muted" role="status">
          Cargando workspaces…
        </p>
      ) : workspaces.length === 0 ? (
        <p className="text-sm text-muted">
          No hay workspaces todavía. Crea el primero desde el selector de proyecto en la cabecera
          del chat.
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
                    className="h-8 rounded-[var(--radio-s)] border border-accent/40 px-2 text-xs text-accent transition-colors hover:bg-accent/10 disabled:cursor-not-allowed disabled:opacity-50"
                    disabled={!workspace.available || actionsDisabled}
                    onClick={() => onOpenWorkspace(workspace.id)}
                    title="Abrir en un chat nuevo"
                    type="button"
                  >
                    Abrir
                  </button>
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
