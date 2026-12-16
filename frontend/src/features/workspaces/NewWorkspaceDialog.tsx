import { useEffect, useRef, useState } from 'react'

import { createWorkspace, type Workspace } from '../../api/workspaces'
import FolderPicker from './FolderPicker'

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : 'No se pudo crear el workspace.'
}

function lastSegment(path: string): string {
  const clean = path.replace(/[\\/]+$/, '')
  return clean.split(/[\\/]/).pop() ?? clean
}

interface NewWorkspaceDialogProps {
  initialPath?: string
  onClose: () => void
  onCreated: (workspace: Workspace) => void
}

export default function NewWorkspaceDialog({
  initialPath,
  onClose,
  onCreated,
}: NewWorkspaceDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null)
  const closeButtonRef = useRef<HTMLButtonElement>(null)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const dialog = dialogRef.current
    if (!dialog) return
    const activeElement = document.activeElement
    const opener = activeElement instanceof HTMLElement ? activeElement : null
    if (!dialog.open) dialog.showModal()
    closeButtonRef.current?.focus()

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') onClose()
    }

    window.addEventListener('keydown', handleKeyDown)
    return () => {
      window.removeEventListener('keydown', handleKeyDown)
      if (dialog.open) dialog.close()
      if (opener?.isConnected) opener.focus()
    }
  }, [onClose])

  async function create(path: string, createMissing: boolean) {
    if (saving) return
    setSaving(true)
    setError(null)
    try {
      onCreated(await createWorkspace(lastSegment(path), path, { createMissing }))
    } catch (createError) {
      setError(errorMessage(createError))
    } finally {
      setSaving(false)
    }
  }

  return (
    <dialog
      aria-labelledby="new-workspace-title"
      className="dialog-panel w-[560px] max-w-[calc(100vw-32px)] rounded-[var(--radio-modal)] border border-line bg-surface p-0 text-text shadow-2xl"
      ref={dialogRef}
    >
      <header className="flex items-start justify-between gap-4 border-b border-line px-5 py-4">
        <div>
          <h2 className="font-serif text-xl" id="new-workspace-title">
            Nuevo workspace
          </h2>
          <p className="mt-1 text-xs text-muted">
            Elige una carpeta existente o crea una nueva. Se usará el nombre de la carpeta.
          </p>
        </div>
        <button
          aria-label="Cerrar"
          className="grid h-8 w-8 shrink-0 place-items-center rounded-[var(--radio-s)] text-muted hover:bg-surface-hover hover:text-text"
          onClick={onClose}
          ref={closeButtonRef}
          type="button"
        >
          <svg aria-hidden="true" className="h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path d="m6 6 12 12M18 6 6 18" strokeLinecap="round" strokeWidth="2" />
          </svg>
        </button>
      </header>
      <div className="max-h-[calc(100vh-160px)] overflow-y-auto p-5">
        <FolderPicker
          initialPath={initialPath}
          onCancel={onClose}
          onSelect={(path, createMissing) => void create(path, createMissing)}
        />
        {saving && (
          <p className="mt-3 text-xs text-muted" role="status">
            Creando workspace…
          </p>
        )}
        {error && (
          <p
            className="mt-3 rounded-[var(--radio-s)] border border-danger/40 bg-toast-error-bg px-3 py-2 text-xs text-toast-error-text"
            role="alert"
          >
            {error}
          </p>
        )}
      </div>
    </dialog>
  )
}
