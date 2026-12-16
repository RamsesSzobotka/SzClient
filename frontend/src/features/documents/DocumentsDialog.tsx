import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { useNavigate } from 'react-router-dom'

import {
  deleteAllAttachments,
  deleteAttachment,
  fetchAttachmentBlob,
  listAttachments,
  reuseAttachment,
  type Attachment,
} from '../../api/attachments'
import type { ChatSummary } from '../../api/chat'

type DocumentKind = 'pdf' | 'word' | 'sheet' | 'code' | 'image' | 'file'

const IMAGE_EXTENSIONS = new Set(['png', 'jpg', 'jpeg', 'webp', 'gif'])
const WORD_EXTENSIONS = new Set(['doc', 'docx', 'odt', 'rtf'])
const SHEET_EXTENSIONS = new Set(['csv', 'xls', 'xlsx', 'ods'])
const CODE_EXTENSIONS = new Set([
  'bat', 'c', 'cfg', 'cjs', 'cpp', 'cs', 'css', 'go', 'h', 'hpp', 'htm', 'html', 'ini',
  'ipynb', 'java', 'js', 'json', 'jsx', 'log', 'md', 'markdown', 'mjs', 'php', 'ps1', 'py',
  'rb', 'rs', 'scss', 'sh', 'sql', 'toml', 'ts', 'tsx', 'txt', 'vue', 'xml', 'yaml', 'yml',
])

const FILE_OUTLINE = (
  <>
    <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z" />
    <path d="M14 2v6h6" />
  </>
)

const KIND_PATHS: Record<DocumentKind, ReactNode> = {
  pdf: FILE_OUTLINE,
  word: (
    <>
      {FILE_OUTLINE}
      <path d="M8 13h8M8 17h5" />
    </>
  ),
  sheet: (
    <>
      {FILE_OUTLINE}
      <path d="M8 13h8M8 17h8M12 13v4" />
    </>
  ),
  code: (
    <>
      {FILE_OUTLINE}
      <path d="m10 13-2 2 2 2M14 13l2 2-2 2" />
    </>
  ),
  image: (
    <>
      <rect height="16" rx="2" width="18" x="3" y="4" />
      <circle cx="9" cy="10" r="1.6" />
      <path d="m5 19 5-5 3 3 2-2 4 4" />
    </>
  ),
  file: FILE_OUTLINE,
}

function extensionOf(filename: string): string {
  const dot = filename.lastIndexOf('.')
  return dot === -1 ? '' : filename.slice(dot + 1).toLowerCase()
}

export function isImageAttachment(attachment: Attachment): boolean {
  return (
    attachment.mime_type.startsWith('image/') ||
    IMAGE_EXTENSIONS.has(extensionOf(attachment.filename))
  )
}

export function documentKind(filename: string): DocumentKind {
  const extension = extensionOf(filename)
  if (extension === 'pdf') return 'pdf'
  if (WORD_EXTENSIONS.has(extension)) return 'word'
  if (SHEET_EXTENSIONS.has(extension)) return 'sheet'
  if (CODE_EXTENSIONS.has(extension)) return 'code'
  if (IMAGE_EXTENSIONS.has(extension)) return 'image'
  return 'file'
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  const kilobytes = bytes / 1024
  if (kilobytes < 1024) return `${Math.round(kilobytes)} KB`
  return `${(kilobytes / 1024).toFixed(1)} MB`
}

function formatDate(value: string): string | null {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return null
  return date.toLocaleDateString('es-ES', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  })
}

function errorMessage(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback
}

function FileIcon({ kind }: { kind: DocumentKind }) {
  return (
    <svg
      aria-hidden="true"
      className="h-5 w-5 shrink-0"
      fill="none"
      stroke="currentColor"
      strokeLinecap="round"
      strokeLinejoin="round"
      strokeWidth="1.8"
      viewBox="0 0 24 24"
    >
      {KIND_PATHS[kind]}
    </svg>
  )
}

function AttachmentPreview({ attachment }: { attachment: Attachment }) {
  const [url, setUrl] = useState<string | null>(null)
  const image = isImageAttachment(attachment)

  useEffect(() => {
    if (!image) return
    let active = true
    let objectUrl: string | null = null
    void fetchAttachmentBlob(attachment.id)
      .then((blob) => {
        if (!active) return
        objectUrl = URL.createObjectURL(blob)
        setUrl(objectUrl)
      })
      .catch(() => undefined)
    return () => {
      active = false
      if (objectUrl) URL.revokeObjectURL(objectUrl)
    }
  }, [attachment.id, image])

  return (
    <span className="grid h-9 w-9 shrink-0 place-items-center overflow-hidden rounded-[var(--radio-s)] border border-line bg-bg text-muted">
      {url ? (
        <img alt={`Vista previa de ${attachment.filename}`} className="h-full w-full object-cover" src={url} />
      ) : (
        <FileIcon kind={documentKind(attachment.filename)} />
      )}
    </span>
  )
}

interface DocumentsDialogProps {
  chats: ChatSummary[]
  onClose: () => void
}

export default function DocumentsDialog({ chats, onClose }: DocumentsDialogProps) {
  const navigate = useNavigate()
  const dialogRef = useRef<HTMLDialogElement>(null)
  const closeButtonRef = useRef<HTMLButtonElement>(null)
  const [items, setItems] = useState<Attachment[]>([])
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [confirmingId, setConfirmingId] = useState<string | null>(null)
  const [confirmingAll, setConfirmingAll] = useState(false)
  const [attachingId, setAttachingId] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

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

  const load = useCallback(async () => {
    setLoading(true)
    setLoadError(null)
    try {
      setItems(await listAttachments())
    } catch (error) {
      setLoadError(errorMessage(error, 'No se pudieron cargar los documentos.'))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void load()
  }, [load])

  async function removeOne(attachment: Attachment) {
    if (busy) return
    setBusy(true)
    setActionError(null)
    try {
      await deleteAttachment(attachment.id, true)
      setItems((current) => current.filter((item) => item.id !== attachment.id))
      setConfirmingId(null)
    } catch (error) {
      setActionError(errorMessage(error, `No se pudo eliminar «${attachment.filename}».`))
    } finally {
      setBusy(false)
    }
  }

  async function removeAll() {
    if (busy) return
    setBusy(true)
    setActionError(null)
    try {
      await deleteAllAttachments()
      setItems([])
      setConfirmingAll(false)
    } catch (error) {
      setActionError(errorMessage(error, 'No se pudieron eliminar los documentos.'))
    } finally {
      setBusy(false)
    }
  }

  async function attachToChat(attachment: Attachment, chat: ChatSummary | null) {
    if (busy) return
    setBusy(true)
    setActionError(null)
    try {
      const reused = await reuseAttachment(attachment.id)
      onClose()
      navigate(chat ? `/chat/${chat.id}` : '/chat', {
        state: { pendingAttachment: reused },
      })
    } catch (error) {
      setActionError(
        errorMessage(error, `No se pudo adjuntar «${attachment.filename}» al chat.`),
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <dialog
      aria-labelledby="documents-title"
      className="dialog-panel flex max-h-[80vh] w-[680px] max-w-[calc(100vw-32px)] flex-col overflow-hidden rounded-[var(--radio-modal)] border border-line bg-surface p-0 text-text shadow-2xl"
      ref={dialogRef}
    >
      <header className="flex shrink-0 items-start justify-between gap-4 border-b border-line px-5 py-4">
        <div>
          <h2 className="font-serif text-xl" id="documents-title">
            Documentos
          </h2>
          <p className="mt-1 text-xs text-muted">
            Archivos que has subido al chat. Puedes eliminarlos aunque ya se hayan enviado.
          </p>
        </div>
        <button
          aria-label="Cerrar documentos"
          className="grid h-8 w-8 shrink-0 place-items-center rounded-[var(--radio-s)] text-muted transition-colors hover:bg-surface-hover hover:text-text"
          onClick={onClose}
          ref={closeButtonRef}
          type="button"
        >
          <svg aria-hidden="true" className="h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path d="m6 6 12 12M18 6 6 18" strokeLinecap="round" strokeWidth="2" />
          </svg>
        </button>
      </header>

      <div className="flex shrink-0 flex-wrap items-center justify-between gap-2 border-b border-line px-5 py-2.5">
        <p className="text-[11px] text-muted" role="status">
          {loading ? 'Cargando…' : `${items.length} ${items.length === 1 ? 'documento' : 'documentos'}`}
        </p>
        {confirmingAll ? (
          <div className="flex items-center gap-2">
            <span className="text-[11px] text-muted">¿Eliminar todos los documentos?</span>
            <button
              className="rounded-[var(--radio-s)] px-2 py-1 text-[11px] text-danger transition-colors hover:bg-surface-hover disabled:opacity-50"
              disabled={busy}
              onClick={() => void removeAll()}
              type="button"
            >
              Sí, eliminar
            </button>
            <button
              className="rounded-[var(--radio-s)] px-2 py-1 text-[11px] text-muted transition-colors hover:bg-surface-hover hover:text-text"
              disabled={busy}
              onClick={() => setConfirmingAll(false)}
              type="button"
            >
              Cancelar
            </button>
          </div>
        ) : (
          <button
            aria-label="Eliminar todos los documentos"
            className="grid h-7 w-7 place-items-center rounded-[var(--radio-s)] text-muted transition-colors hover:bg-surface-hover hover:text-danger disabled:cursor-not-allowed disabled:opacity-50"
            disabled={loading || busy || items.length === 0}
            onClick={() => {
              setConfirmingId(null)
              setConfirmingAll(true)
            }}
            title="Eliminar todos"
            type="button"
          >
            <svg aria-hidden="true" className="h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path d="M3 6h18" strokeLinecap="round" strokeWidth="1.8" />
              <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6" strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.8" />
              <path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M10 11v6M14 11v6" strokeLinecap="round" strokeWidth="1.8" />
            </svg>
          </button>
        )}
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto px-3 py-2">
        {loading ? (
          <p className="px-2 py-3 text-xs text-muted" role="status">
            Cargando documentos…
          </p>
        ) : loadError ? (
          <div className="grid gap-2 px-2 py-3">
            <p className="text-xs leading-relaxed text-danger" role="alert">
              {loadError}
            </p>
            <button
              className="w-fit text-xs text-accent hover:text-text"
              onClick={() => void load()}
              type="button"
            >
              Reintentar
            </button>
          </div>
        ) : items.length === 0 ? (
          <p className="px-2 py-3 text-xs leading-relaxed text-muted">No hay documentos guardados.</p>
        ) : (
          <ul className="grid gap-1">
            {items.map((attachment) => {
              const date = formatDate(attachment.created_at)
              return (
                <li
                  className="rounded-[var(--radio-s)] px-2 py-2 transition-colors hover:bg-surface-hover"
                  key={attachment.id}
                >
                  <div className="flex items-center gap-3">
                    <AttachmentPreview attachment={attachment} />
                    <div className="min-w-0 flex-1">
                    <p className="truncate text-[13px] text-text" title={attachment.filename}>
                      {attachment.filename}
                    </p>
                    <p className="text-[11px] text-muted">
                      {formatSize(attachment.size_bytes)}
                      {date ? ` · ${date}` : ''}
                    </p>
                    </div>
                    <button
                      aria-controls={`attach-${attachment.id}`}
                      aria-expanded={attachingId === attachment.id}
                      aria-label={`Adjuntar «${attachment.filename}» a un chat`}
                      className={`grid h-7 w-7 shrink-0 place-items-center rounded-[var(--radio-s)] transition-colors disabled:opacity-50 ${
                        attachingId === attachment.id
                          ? 'bg-surface-hover text-text'
                          : 'text-muted hover:bg-surface-hover hover:text-text'
                      }`}
                      disabled={busy}
                      onClick={() => {
                        setActionError(null)
                        setConfirmingAll(false)
                        setConfirmingId(null)
                        setAttachingId(attachingId === attachment.id ? null : attachment.id)
                      }}
                      title="Adjuntar a un chat"
                      type="button"
                    >
                      <svg aria-hidden="true" className="h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2Z" strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.8" />
                        <path d="M12 7v6M9 10h6" strokeLinecap="round" strokeWidth="1.8" />
                      </svg>
                    </button>
                  {confirmingId === attachment.id ? (
                    <div className="flex shrink-0 items-center gap-1">
                      <button
                        aria-label="Confirmar eliminación"
                        className="grid h-7 w-7 place-items-center rounded-[var(--radio-s)] text-danger transition-colors hover:bg-surface-hover disabled:opacity-50"
                        disabled={busy}
                        onClick={() => void removeOne(attachment)}
                        title="Eliminar"
                        type="button"
                      >
                        <svg aria-hidden="true" className="h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path d="M20 6 9 17l-5-5" strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" />
                        </svg>
                      </button>
                      <button
                        aria-label="Cancelar eliminación"
                        className="grid h-7 w-7 place-items-center rounded-[var(--radio-s)] text-muted transition-colors hover:bg-surface-hover hover:text-text"
                        disabled={busy}
                        onClick={() => setConfirmingId(null)}
                        title="Cancelar"
                        type="button"
                      >
                        <svg aria-hidden="true" className="h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path d="m6 6 12 12M18 6 6 18" strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" />
                        </svg>
                      </button>
                    </div>
                  ) : (
                    <button
                      aria-label={`Eliminar «${attachment.filename}»`}
                      className="grid h-7 w-7 shrink-0 place-items-center rounded-[var(--radio-s)] text-muted transition-colors hover:bg-surface-hover hover:text-danger"
                      onClick={() => {
                        setActionError(null)
                        setConfirmingAll(false)
                        setAttachingId(null)
                        setConfirmingId(attachment.id)
                      }}
                      title="Eliminar"
                      type="button"
                    >
                      <svg aria-hidden="true" className="h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path d="M3 6h18" strokeLinecap="round" strokeWidth="1.8" />
                        <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6" strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.8" />
                        <path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M10 11v6M14 11v6" strokeLinecap="round" strokeWidth="1.8" />
                      </svg>
                    </button>
                  )}
                  </div>
                  {attachingId === attachment.id && (
                    <div
                      className="mt-2 rounded-[var(--radio-s)] border border-line bg-bg p-2"
                      id={`attach-${attachment.id}`}
                    >
                      <div className="mb-1 flex items-center justify-between gap-2 px-1">
                        <p className="text-[10px] font-bold uppercase tracking-[.12em] text-muted">
                          Adjuntar a un chat
                        </p>
                        <button
                          className="rounded-[var(--radio-s)] px-2 py-0.5 text-[11px] text-muted transition-colors hover:bg-surface-hover hover:text-text"
                          disabled={busy}
                          onClick={() => setAttachingId(null)}
                          type="button"
                        >
                          Cancelar
                        </button>
                      </div>
                      <div className="grid max-h-40 gap-0.5 overflow-y-auto">
                        <button
                          className="flex h-8 min-w-0 items-center gap-2 rounded-[var(--radio-s)] px-2 text-left text-xs text-accent transition-colors hover:bg-surface-hover hover:text-text disabled:opacity-50"
                          disabled={busy}
                          onClick={() => void attachToChat(attachment, null)}
                          type="button"
                        >
                          <svg aria-hidden="true" className="h-3.5 w-3.5 shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path d="M12 5v14M5 12h14" strokeLinecap="round" strokeWidth="2" />
                          </svg>
                          <span>Nuevo chat</span>
                        </button>
                        {chats.map((chat) => (
                          <button
                            className="flex h-8 min-w-0 items-center rounded-[var(--radio-s)] px-2 text-left text-xs text-muted transition-colors hover:bg-surface-hover hover:text-text disabled:opacity-50"
                            disabled={busy}
                            key={chat.id}
                            onClick={() => void attachToChat(attachment, chat)}
                            title={chat.title}
                            type="button"
                          >
                            <span className="truncate">{chat.title}</span>
                          </button>
                        ))}
                        {chats.length === 0 && (
                          <p className="px-1 py-1 text-[11px] text-muted">
                            No hay chats existentes.
                          </p>
                        )}
                      </div>
                    </div>
                  )}
                </li>
              )
            })}
          </ul>
        )}
        {actionError && (
          <p
            className="mx-2 mt-2 rounded-[var(--radio-s)] border border-danger/40 bg-toast-error-bg px-3 py-2 text-xs text-toast-error-text"
            role="alert"
          >
            {actionError}
          </p>
        )}
      </div>
    </dialog>
  )
}
