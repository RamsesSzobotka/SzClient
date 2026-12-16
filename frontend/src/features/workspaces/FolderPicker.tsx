import { useEffect, useState, type FormEvent } from 'react'

import { browseDirectories, type WorkspaceBrowse } from '../../api/workspaces'

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : 'No se pudieron explorar las carpetas.'
}

interface FolderPickerProps {
  initialPath?: string
  onSelect: (path: string, createMissing: boolean) => void
  onCancel: () => void
}

export default function FolderPicker({ initialPath, onSelect, onCancel }: FolderPickerProps) {
  const [browse, setBrowse] = useState<WorkspaceBrowse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [newFolderName, setNewFolderName] = useState('')
  const [validationError, setValidationError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    void (async () => {
      try {
        const loaded = await browseDirectories(initialPath)
        if (active) setBrowse(loaded)
      } catch (loadError) {
        if (!active) return
        setError(errorMessage(loadError))
        // La ruta inicial puede haber desaparecido (workspace a reconectar): cae al home.
        if (initialPath) {
          try {
            const fallback = await browseDirectories()
            if (active) setBrowse(fallback)
          } catch {
            // Sin acceso a ninguna carpeta; queda el error y el botón de reintentar.
          }
        }
      } finally {
        if (active) setLoading(false)
      }
    })()
    return () => {
      active = false
    }
  }, [initialPath])

  async function openPath(path?: string) {
    setLoading(true)
    setError(null)
    try {
      setBrowse(await browseDirectories(path))
    } catch (loadError) {
      setError(errorMessage(loadError))
    } finally {
      setLoading(false)
    }
  }

  function handleCreateFolder(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!browse) return

    const name = newFolderName.trim()
    if (!name) {
      setValidationError('Escribe un nombre para la carpeta.')
      return
    }
    if (
      name.includes('/') ||
      name.includes('\\') ||
      name.includes('..') ||
      /^[a-zA-Z]:/.test(name)
    ) {
      setValidationError('El nombre no puede contener «/», «\\» ni «..» ni ser una ruta absoluta.')
      return
    }

    setValidationError(null)
    const base = browse.path.replace(/[\\/]+$/, '')
    onSelect(`${base}/${name}`, true)
  }

  return (
    <div className="grid gap-3 rounded-[var(--radio)] border border-line bg-bg p-3">
      <div className="flex items-center justify-between gap-2">
        <p className="text-xs font-semibold text-text">Elegir carpeta</p>
        <button
          className="text-xs text-muted hover:text-text"
          onClick={onCancel}
          type="button"
        >
          Cancelar
        </button>
      </div>

      {browse && browse.roots.length > 0 && (
        <div className="flex flex-wrap gap-1">
          {browse.roots.map((root) => (
            <button
              className="max-w-40 truncate rounded-[var(--radio-s)] border border-line px-2 py-1 text-xs text-muted transition-colors hover:bg-surface-hover hover:text-text"
              key={root.path}
              onClick={() => void openPath(root.path)}
              title={root.path}
              type="button"
            >
              {root.name}
            </button>
          ))}
        </div>
      )}

      {error && (
        <div className="grid gap-2">
          <p className="text-xs text-danger" role="alert">
            {error}
          </p>
          <button
            className="w-fit text-xs text-accent hover:text-text"
            onClick={() => void openPath(browse?.path)}
            type="button"
          >
            Reintentar
          </button>
        </div>
      )}

      {loading ? (
        <p className="text-xs text-muted" role="status">
          Cargando carpetas…
        </p>
      ) : browse ? (
        <div className="grid gap-2">
          <div className="flex items-center gap-2">
            <button
              className="h-8 shrink-0 rounded-[var(--radio-s)] border border-line px-2 text-xs text-muted transition-colors hover:bg-surface-hover hover:text-text disabled:cursor-not-allowed disabled:opacity-50"
              disabled={!browse.parent}
              onClick={() => browse.parent && void openPath(browse.parent)}
              type="button"
            >
              Subir
            </button>
            <p
              className="min-w-0 flex-1 select-all truncate rounded-[var(--radio-s)] bg-surface px-2 py-1 font-mono text-[11px] text-muted"
              title={browse.path}
            >
              {browse.path}
            </p>
          </div>

          <div className="max-h-52 overflow-y-auto rounded-[var(--radio-s)] border border-line">
            {browse.directories.length === 0 ? (
              <p className="px-3 py-2 text-xs text-muted">No hay subcarpetas.</p>
            ) : (
              browse.directories.map((directory) => (
                <button
                  className="flex w-full items-center gap-2 px-3 py-1.5 text-left text-xs text-muted transition-colors hover:bg-surface-hover hover:text-text"
                  key={directory.path}
                  onClick={() => void openPath(directory.path)}
                  title={directory.path}
                  type="button"
                >
                  <svg
                    aria-hidden="true"
                    className="h-3.5 w-3.5 shrink-0"
                    fill="none"
                    stroke="currentColor"
                    viewBox="0 0 24 24"
                  >
                    <path
                      d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"
                      strokeLinejoin="round"
                      strokeWidth="1.8"
                    />
                  </svg>
                  <span className="truncate">{directory.name}</span>
                </button>
              ))
            )}
          </div>

          <button
            className="w-fit rounded-[var(--radio-s)] bg-accent px-3 py-2 text-xs font-semibold text-send-text transition-colors hover:bg-send-hover"
            onClick={() => onSelect(browse.path, false)}
            type="button"
          >
            Usar esta carpeta
          </button>

          <form className="flex items-end gap-2" onSubmit={handleCreateFolder}>
            <label className="grid min-w-0 flex-1 gap-1 text-xs text-muted">
              Nueva carpeta
              <input
                autoComplete="off"
                className="h-8 rounded-[var(--radio-s)] border border-line bg-surface px-2 text-sm text-text outline-none focus:border-accent"
                onChange={(event) => setNewFolderName(event.target.value)}
                placeholder="Nombre de la carpeta"
                value={newFolderName}
              />
            </label>
            <button
              className="h-8 shrink-0 rounded-[var(--radio-s)] border border-line px-3 text-xs text-muted transition-colors hover:bg-surface-hover hover:text-text"
              type="submit"
            >
              Crear y usar
            </button>
          </form>
          {validationError && (
            <p className="text-xs text-danger" role="alert">
              {validationError}
            </p>
          )}
        </div>
      ) : null}
    </div>
  )
}
