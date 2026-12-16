import { useEffect, useRef } from 'react'

import type { FileChange } from '../../lib/diff'
import { parseDiff } from '../../lib/diff'

const ACTION_LABELS: Record<string, string> = {
  write: 'Escritura',
  edit: 'Edición',
  delete: 'Eliminación',
  create_directory: 'Carpeta creada',
}

const LINE_CLASSES = {
  add: 'text-diff-add',
  del: 'text-diff-del',
  ctx: 'text-diff-ctx',
  head: 'text-diff-head',
} as const

interface DiffDialogProps {
  change: FileChange
  reverting: boolean
  onRevert: () => void
  onClose: () => void
}

export default function DiffDialog({ change, reverting, onRevert, onClose }: DiffDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null)
  const closeButtonRef = useRef<HTMLButtonElement>(null)
  const lines = parseDiff(change.diff)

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

  return (
    <dialog
      aria-labelledby="diff-title"
      className="dialog-panel flex h-[460px] max-h-[calc(100vh-48px)] w-[480px] max-w-[calc(100vw-32px)] flex-col overflow-hidden rounded-[var(--radio-modal)] border border-line bg-surface p-0 text-text shadow-2xl"
      ref={dialogRef}
    >
      <header className="flex shrink-0 items-start justify-between gap-4 border-b border-line px-4 py-3">
        <div className="min-w-0">
          <h2 className="truncate font-mono text-sm" id="diff-title" title={change.path}>
            {change.path}
          </h2>
          <p className="mt-1 text-[11px] text-muted">
            {ACTION_LABELS[change.action] ?? change.action}
          </p>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          {change.canRevert && (
            <button
              aria-label="Deshacer este archivo"
              className="grid h-[26px] w-[26px] shrink-0 place-items-center rounded-[var(--radio-s)] text-muted transition-colors hover:bg-surface-hover hover:text-text disabled:cursor-not-allowed disabled:opacity-50"
              disabled={reverting}
              onClick={onRevert}
              title="Deshacer este archivo"
              type="button"
            >
              <svg
                aria-hidden="true"
                className="h-4 w-4"
                fill="none"
                stroke="currentColor"
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth="1.8"
                viewBox="0 0 24 24"
              >
                <path d="M9 14 4 9l5-5" />
                <path d="M4 9h10.5a5.5 5.5 0 0 1 5.5 5.5v0a5.5 5.5 0 0 1-5.5 5.5H11" />
              </svg>
            </button>
          )}
          <button
            aria-label="Cerrar diff"
            className="grid h-8 w-8 shrink-0 place-items-center rounded-[var(--radio-s)] text-muted hover:bg-surface-hover hover:text-text"
            onClick={onClose}
            ref={closeButtonRef}
            type="button"
          >
            <svg aria-hidden="true" className="h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path d="m6 6 12 12M18 6 6 18" strokeLinecap="round" strokeWidth="2" />
            </svg>
          </button>
        </div>
      </header>
      <div className="min-h-0 flex-1 overflow-auto">
        {lines.length === 0 ? (
          <p className="px-4 py-5 text-xs text-muted">
            Este cambio no tiene contenido de diff.
          </p>
        ) : (
          <pre className="w-max min-w-full px-4 py-3 font-mono text-[10.5px] leading-[1.55]">
            {lines.map((line, index) => (
              <span className={`block whitespace-pre ${LINE_CLASSES[line.kind]}`} key={index}>
                {line.text || ' '}
              </span>
            ))}
          </pre>
        )}
      </div>
    </dialog>
  )
}
