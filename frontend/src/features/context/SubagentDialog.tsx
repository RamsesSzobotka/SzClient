import { useEffect, useRef, useState } from 'react'

import {
  getAgentRun,
  listMessages,
  type AgentRun,
  type ChatMessage,
} from '../../api/chat'

const RUN_STATUS_LABELS: Record<string, string> = {
  running: 'Ejecutando',
  completed: 'Completado',
  interrupted: 'Interrumpido',
  error: 'Error',
}

const RUN_STATUS_CLASSES: Record<string, string> = {
  running: 'text-warn',
  completed: 'text-accent-strong',
  interrupted: 'text-muted',
  error: 'text-danger',
}

const TOOL_STATUS_LABELS: Record<string, string> = {
  completed: 'Completado',
  denied: 'Denegado',
  error: 'Error',
  pending_approval: 'Pendiente de aprobación',
}

function errorMessage(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback
}

function toolStatusLabel(value: unknown): string {
  return typeof value === 'string' ? (TOOL_STATUS_LABELS[value] ?? value) : '—'
}

function toolArguments(value: unknown): string {
  return typeof value === 'string' && value.trim() ? value : 'Sin argumentos.'
}

interface SubagentDialogProps {
  chatId: string
  run: AgentRun
  onClose: () => void
}

export default function SubagentDialog({ chatId, run, onClose }: SubagentDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null)
  const closeButtonRef = useRef<HTMLButtonElement>(null)
  const onCloseRef = useRef(onClose)
  const [currentRun, setCurrentRun] = useState(run)
  const [messages, setMessages] = useState<ChatMessage[] | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)

  useEffect(() => {
    onCloseRef.current = onClose
  }, [onClose])

  useEffect(() => {
    const dialog = dialogRef.current
    if (!dialog) return
    const activeElement = document.activeElement
    const opener = activeElement instanceof HTMLElement ? activeElement : null
    if (!dialog.open) dialog.showModal()
    closeButtonRef.current?.focus()

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') onCloseRef.current()
    }

    window.addEventListener('keydown', handleKeyDown)
    return () => {
      window.removeEventListener('keydown', handleKeyDown)
      if (dialog.open) dialog.close()
      if (opener?.isConnected) opener.focus()
    }
  }, [])

  useEffect(() => {
    let active = true

    async function load() {
      try {
        const [nextRun, loadedMessages] = await Promise.all([
          getAgentRun(chatId, run.id),
          listMessages(chatId),
        ])
        if (!active) return
        setCurrentRun(nextRun)
        setMessages(loadedMessages)
        setLoadError(null)
      } catch (error) {
        if (active) {
          setLoadError(errorMessage(error, 'No se pudo cargar la ejecución.'))
        }
      }
    }

    void load()
    if (currentRun.status !== 'running') {
      return () => {
        active = false
      }
    }
    const timer = window.setInterval(() => void load(), 2000)
    return () => {
      active = false
      window.clearInterval(timer)
    }
  }, [chatId, run.id, currentRun.status])

  const toolMessages = (messages ?? []).filter(
    (message) =>
      message.role === 'tool' && message.metadata_json.agent_run_id === run.id,
  )
  const statusClass = RUN_STATUS_CLASSES[currentRun.status] ?? 'text-muted'

  return (
    <dialog
      aria-labelledby="subagent-title"
      className="dialog-panel flex h-[520px] max-h-[calc(100vh-48px)] w-[560px] max-w-[calc(100vw-32px)] flex-col overflow-hidden rounded-[var(--radio-modal)] border border-line bg-surface p-0 text-text shadow-2xl"
      ref={dialogRef}
    >
      <header className="flex shrink-0 items-start justify-between gap-4 border-b border-line px-4 py-3">
        <div className="min-w-0">
          <h2 className="truncate text-sm font-semibold" id="subagent-title">
            {currentRun.agent_name}
          </h2>
          <p className={`mt-1 flex items-center gap-2 text-[11px] ${statusClass}`}>
            {currentRun.status === 'running' && (
              <span className="h-2.5 w-2.5 animate-pulse rounded-[2px] bg-warn" />
            )}
            {RUN_STATUS_LABELS[currentRun.status] ?? currentRun.status}
          </p>
        </div>
        <button
          aria-label="Cerrar ejecución"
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
      <div className="grid min-h-0 flex-1 content-start gap-4 overflow-y-auto px-4 py-4">
        {loadError && (
          <p className="text-[11px] leading-relaxed text-danger" role="alert">
            {loadError}
          </p>
        )}
        <section className="grid gap-2">
          <h3 className="text-[10px] font-bold uppercase tracking-[.12em] text-muted">Tarea</h3>
          <p className="whitespace-pre-wrap text-xs leading-relaxed text-text">{currentRun.task}</p>
        </section>
        <section className="grid gap-2">
          <h3 className="text-[10px] font-bold uppercase tracking-[.12em] text-muted">
            Razonamiento
          </h3>
          {currentRun.thinking ? (
            <pre className="max-h-40 overflow-auto whitespace-pre-wrap rounded-[var(--radio-s)] border border-line bg-thinking-bg p-2 font-mono text-[11px] leading-relaxed text-muted">
              {currentRun.thinking}
            </pre>
          ) : (
            <p className="text-xs text-muted">Sin razonamiento registrado.</p>
          )}
        </section>
        <section className="grid gap-2">
          <h3 className="text-[10px] font-bold uppercase tracking-[.12em] text-muted">
            Herramientas
          </h3>
          {messages === null ? (
            <p className="text-xs text-muted" role="status">
              Cargando llamadas…
            </p>
          ) : toolMessages.length === 0 ? (
            <p className="text-xs text-muted">Sin llamadas a herramientas.</p>
          ) : (
            <ul className="grid gap-2">
              {toolMessages.map((message) => (
                <li
                  className="grid gap-1.5 rounded-[var(--radio-s)] border border-line bg-bg px-2.5 py-2"
                  key={message.id}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate font-mono text-[11px] text-text">
                      {typeof message.metadata_json.tool === 'string'
                        ? message.metadata_json.tool
                        : 'Herramienta'}
                    </span>
                    <span className="shrink-0 text-[10px] text-muted">
                      {toolStatusLabel(message.metadata_json.result)}
                    </span>
                  </div>
                  <pre className="max-h-24 overflow-auto whitespace-pre-wrap break-words rounded-[var(--radio-s)] bg-pre-bg p-2 font-mono text-[10.5px] text-pre-text">
                    {toolArguments(message.metadata_json.arguments)}
                  </pre>
                  <pre className="max-h-24 overflow-auto whitespace-pre-wrap break-words text-[10.5px] text-muted">
                    {message.content}
                  </pre>
                </li>
              ))}
            </ul>
          )}
        </section>
        {(currentRun.result || currentRun.error) && (
          <section className="grid gap-2">
            <h3 className="text-[10px] font-bold uppercase tracking-[.12em] text-muted">
              {currentRun.error ? 'Error' : 'Resultado'}
            </h3>
            <p
              className={`whitespace-pre-wrap text-xs leading-relaxed ${
                currentRun.error ? 'text-danger' : 'text-text'
              }`}
            >
              {currentRun.error ?? currentRun.result}
            </p>
          </section>
        )}
      </div>
      <footer className="flex shrink-0 justify-end border-t border-line px-4 py-3">
        <button
          className="h-8 rounded-[var(--radio-s)] border border-line px-3 text-xs text-muted transition-colors hover:bg-surface-hover hover:text-text"
          onClick={onClose}
          type="button"
        >
          Volver al chat
        </button>
      </footer>
    </dialog>
  )
}
