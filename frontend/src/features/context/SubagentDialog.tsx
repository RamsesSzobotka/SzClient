import { useEffect, useRef, useState } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

import {
  getAgentRun,
  listMessages,
  type AgentRun,
  type ChatMessage,
} from '../../api/chat'
import type { LiveToolActivity } from '../../hooks/liveToolActivity'
import { useStickToBottom } from '../../hooks/useStickToBottom'
import ThinkingTimeline, { ToolIcon } from '../../components/ThinkingTimeline'
import Collapsible from './Collapsible'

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
  background: 'En segundo plano',
  completed: 'Completado',
  denied: 'Denegado',
  error: 'Error',
  pending_approval: 'Pendiente de aprobación',
}

interface ToolActivity {
  id: string
  name: string
  status: string
  arguments?: string
  result?: string
  thinkingOffset?: number
}

function errorMessage(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback
}

function formatToolResult(value: unknown): string | undefined {
  if (value === null || value === undefined) return undefined
  if (typeof value === 'string') return value
  return JSON.stringify(value, null, 2)
}

function readPersistedTool(message: ChatMessage): ToolActivity | null {
  const metadata = message.metadata_json
  const id = metadata.tool_call_id
  if (typeof id !== 'string') return null

  return {
    id,
    name: typeof metadata.tool === 'string' ? metadata.tool : 'Herramienta',
    status: typeof metadata.result === 'string' ? metadata.result : 'completed',
    arguments: typeof metadata.arguments === 'string' ? metadata.arguments : undefined,
    result: message.content || undefined,
    thinkingOffset:
      typeof metadata.thinking_offset === 'number' ? metadata.thinking_offset : undefined,
  }
}

function ToolRow({ tool }: { tool: ToolActivity }) {
  const [open, setOpen] = useState(false)
  const hasDetails = Boolean(tool.arguments || tool.result)

  return (
    <div className="rounded-[var(--radio-s)] border border-line bg-bg">
      <button
        aria-expanded={hasDetails ? open : undefined}
        className="flex w-full items-center justify-between gap-2 px-2 py-1 text-left disabled:cursor-default"
        disabled={!hasDetails}
        onClick={() => setOpen((value) => !value)}
        type="button"
      >
        <span className="flex min-w-0 items-center gap-1.5">
          <ToolIcon />
          <span className="truncate font-mono text-[11px] text-text">{tool.name}</span>
          {tool.status === 'running' && (
            <span
              aria-label="Herramienta en ejecución"
              className="h-2.5 w-2.5 shrink-0 animate-pulse rounded-[2px] bg-warn"
              role="status"
            />
          )}
          {tool.status === 'background' && (
            <span
              aria-label="Herramienta en segundo plano"
              className="h-2.5 w-2.5 shrink-0 animate-pulse rounded-[2px] bg-info"
              role="status"
            />
          )}
        </span>
        <span
          className={`shrink-0 text-[10px] ${
            tool.status === 'background' ? 'text-info' : 'text-muted'
          }`}
        >
          {tool.status === 'running'
            ? 'Ejecutando'
            : TOOL_STATUS_LABELS[tool.status] ?? tool.status}
        </span>
      </button>
      {open && hasDetails && (
        <div className="grid gap-1 border-t border-line px-2 py-1.5">
          {tool.arguments && (
            <pre className="max-h-24 overflow-auto whitespace-pre-wrap break-words rounded-[var(--radio-s)] bg-pre-bg p-1.5 font-mono text-[10px] text-pre-text">
              {tool.arguments}
            </pre>
          )}
          {tool.result && (
            <pre className="max-h-24 overflow-auto whitespace-pre-wrap break-words text-[10px] text-muted">
              {tool.result}
            </pre>
          )}
        </div>
      )}
    </div>
  )
}

interface SubagentDialogProps {
  chatId: string
  run: AgentRun
  liveTools?: LiveToolActivity[]
  onClose: () => void
}

export default function SubagentDialog({
  chatId,
  run,
  liveTools,
  onClose,
}: SubagentDialogProps) {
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
        const nextRun = await getAgentRun(chatId, run.id)
        if (!active) return
        setCurrentRun(nextRun)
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

  // Los mensajes persistidos solo cambian al empezar y al terminar la ejecución:
  // no se vuelve a descargar la conversación completa en cada sondeo.
  useEffect(() => {
    let active = true
    void listMessages(chatId)
      .then((loadedMessages) => {
        if (active) setMessages(loadedMessages)
      })
      .catch((error: unknown) => {
        if (active) {
          setLoadError(errorMessage(error, 'No se pudo cargar la ejecución.'))
        }
      })
    return () => {
      active = false
    }
  }, [chatId, currentRun.status])

  const { ref: transcriptRef, onScroll: handleTranscriptScroll } =
    useStickToBottom<HTMLDivElement>(currentRun)

  const toolMessages = (messages ?? []).filter(
    (message) =>
      message.role === 'tool' && message.metadata_json.agent_run_id === run.id,
  )
  const toolsById = new Map<string, ToolActivity>()
  for (const tool of liveTools ?? []) {
    toolsById.set(tool.toolCallId, {
      id: tool.toolCallId,
      name: tool.name,
      status: tool.status,
      arguments: tool.arguments,
      result: formatToolResult(tool.result),
    })
  }
  for (const message of toolMessages) {
    const tool = readPersistedTool(message)
    if (tool) toolsById.set(tool.id, tool)
  }
  const tools = [...toolsById.values()]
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
      <div
        className="grid min-h-0 flex-1 content-start gap-4 overflow-y-auto px-4 py-4"
        onScroll={handleTranscriptScroll}
        ref={transcriptRef}
      >
        {loadError && (
          <p className="text-[11px] leading-relaxed text-danger" role="alert">
            {loadError}
          </p>
        )}
        <Collapsible defaultOpen id="task" title="Tarea">
          <p className="whitespace-pre-wrap text-xs leading-relaxed text-text">{currentRun.task}</p>
        </Collapsible>
        <Collapsible defaultOpen id="thinking" title="Pensando">
          {currentRun.thinking || tools.length > 0 ? (
            <div className="max-h-64 overflow-auto rounded-[var(--radio-s)] border border-line bg-thinking-bg p-2 font-mono text-[11px] leading-relaxed text-muted">
              <ThinkingTimeline
                thinking={currentRun.thinking ?? ''}
                tools={tools}
                renderTool={(tool) => <ToolRow tool={tool} />}
              />
            </div>
          ) : (
            <p className="text-xs text-muted">Sin razonamiento registrado.</p>
          )}
        </Collapsible>
        {(currentRun.result || currentRun.error) && (
          <div className="grid gap-1.5">
            <p className="text-[10px] font-bold uppercase tracking-[.12em] text-muted">
              {currentRun.error ? 'Error' : 'Respuesta'}
            </p>
            {currentRun.error ? (
              <p className="whitespace-pre-wrap text-xs leading-relaxed text-danger">
                {currentRun.error}
              </p>
            ) : currentRun.result ? (
              <div className="assistant-markdown text-xs leading-relaxed text-text">
                <ReactMarkdown
                  remarkPlugins={[remarkGfm]}
                  components={{
                    a: ({ href, children }) => (
                      <a href={href} rel="noopener noreferrer" target="_blank">
                        {children}
                      </a>
                    ),
                  }}
                >
                  {currentRun.result}
                </ReactMarkdown>
              </div>
            ) : null}
          </div>
        )}
        {currentRun.status === 'running' &&
          !currentRun.result &&
          !currentRun.error && (
            <p className="text-xs text-muted" role="status">
              Ejecutando…
            </p>
          )}
      </div>
      <footer className="flex shrink-0 justify-end border-t border-line px-4 py-3">
        <button
          aria-label="Volver al chat"
          className="grid h-8 w-8 place-items-center rounded-[var(--radio-s)] border border-line text-muted transition-colors hover:bg-surface-hover hover:text-text"
          onClick={onClose}
          title="Volver al chat"
          type="button"
        >
          <svg aria-hidden="true" className="h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path d="M19 12H5M12 19l-7-7 7-7" strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" />
          </svg>
        </button>
      </footer>
    </dialog>
  )
}
