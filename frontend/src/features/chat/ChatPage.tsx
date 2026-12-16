import { memo, useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useLocation, useNavigate, useOutletContext } from 'react-router-dom'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

import {
  getAgent,
  listAgentPermissions,
  listAgents,
  type AgentSummary,
  type AgentType,
  type ToolSummary,
} from '../../api/agents'
import {
  createChat,
  listMessages,
  regenerateChatMessage,
  streamChat,
  type ChatMessage,
  type ChatStreamEvent,
} from '../../api/chat'
import { decideAuthorization } from '../../api/approvals'
import {
  deleteAttachment,
  uploadAttachment,
  type AttachmentSummary,
} from '../../api/attachments'
import { listModels, type ProviderModel } from '../../api/models'
import AgentConfigForm from '../../components/AgentConfigForm'
import ThinkingTimeline from '../../components/ThinkingTimeline'
import {
  EMPTY_AGENT_CONFIG,
  agentConfigFrom,
  agentConfigToPayload,
  mergeAgentConfig,
  type AgentConfigPatch,
  type AgentConfigValue,
} from '../../lib/agentConfig'
import {
  type LiveToolActivity,
  type LiveToolActivityMap,
} from '../../hooks/liveToolActivity'
import { useStickToBottom } from '../../hooks/useStickToBottom'

interface ChatOutletContext {
  refreshChats: () => Promise<void>
  workspaceId: string | null
  notifyContextRefresh: () => void
  liveTools: LiveToolActivityMap
  recordLiveTool: (activity: LiveToolActivity) => void
}

interface Toast {
  kind: 'error' | 'warning' | 'success'
  message: string
}

type AgentApprovalAction = 'create' | 'update' | 'delete'

type ApprovalRequest =
  | {
      kind: 'command'
      authorizationId: string
      command: string
      cwd: string
      background: boolean
    }
  | {
      kind: 'delete_file'
      authorizationId: string
      path: string
    }
  | {
      kind: 'agent'
      authorizationId: string
      action: AgentApprovalAction
      agentId?: string
      agent: AgentConfigPatch | null
    }

function readStringList(value: unknown): string[] | undefined {
  if (!Array.isArray(value)) return undefined
  return value.filter((item): item is string => typeof item === 'string')
}

function readProposedAgent(data: Record<string, unknown>): AgentConfigPatch {
  const patch: AgentConfigPatch = {}
  if (typeof data.name === 'string') patch.name = data.name
  if (typeof data.description === 'string') patch.description = data.description
  if (typeof data.specialty === 'string' || data.specialty === null) {
    patch.specialty = data.specialty
  }
  if (typeof data.system_prompt === 'string') patch.system_prompt = data.system_prompt
  const allowedTools = readStringList(data.allowed_tools)
  if (allowedTools) patch.allowed_tools = allowedTools
  if (typeof data.use_mcp === 'boolean') patch.use_mcp = data.use_mcp
  if (typeof data.enabled === 'boolean') patch.enabled = data.enabled
  return patch
}

function readApprovalRequest(data: Record<string, unknown>): ApprovalRequest | null {
  if (typeof data.authorization_id !== 'string') return null

  if (
    data.kind === 'command' &&
    typeof data.command === 'string' &&
    typeof data.cwd === 'string'
  ) {
    return {
      kind: 'command',
      authorizationId: data.authorization_id,
      command: data.command,
      cwd: data.cwd,
      background: data.background === true,
    }
  }

  if (data.kind === 'delete_file' && typeof data.path === 'string') {
    return {
      kind: 'delete_file',
      authorizationId: data.authorization_id,
      path: data.path,
    }
  }

  if (
    data.kind === 'agent' &&
    (data.action === 'create' || data.action === 'update' || data.action === 'delete')
  ) {
    return {
      kind: 'agent',
      authorizationId: data.authorization_id,
      action: data.action,
      agent: isRecord(data.agent) ? readProposedAgent(data.agent) : null,
      ...(typeof data.agent_id === 'string' ? { agentId: data.agent_id } : {}),
    }
  }

  return null
}

function approvalTitle(approval: ApprovalRequest): string {
  if (approval.kind === 'command') {
    return approval.background
      ? '¿Autorizar este comando en segundo plano?'
      : '¿Autorizar este comando?'
  }
  if (approval.kind === 'delete_file') return '¿Autorizar la eliminación de esta ruta?'

  const actionTitles: Record<AgentApprovalAction, string> = {
    create: '¿Autorizar la creación del agente?',
    update: '¿Autorizar los cambios al agente?',
    delete: '¿Autorizar la eliminación del agente?',
  }
  return actionTitles[approval.action]
}

function approvalResultMessage(approval: ApprovalRequest, approved: boolean): string {
  const result = approved ? 'aprobada' : 'denegada'
  if (approval.kind === 'command') {
    return `Comando ${approved ? 'aprobado' : 'denegado'}.`
  }
  return approval.kind === 'delete_file'
    ? `Eliminación ${result}.`
    : `Operación del agente ${result}.`
}

interface ContextUsage {
  tokens: number | null
  percentage: number | null
}

const MODEL_SELECTION_STORAGE_KEY = 'szclient.chat.model'
const MAX_ATTACHMENTS = 5
const ATTACHMENT_ACCEPT =
  '.png,.jpg,.jpeg,.webp,.gif,.txt,.md,.markdown,.csv,.json,.log,.html,.pdf,.docx,.py,.ts,.tsx,.js,.jsx,.sql,.yaml,.yml'

interface PendingAttachment extends AttachmentSummary {
  /** Sólo para imágenes: miniatura local antes de enviar. */
  previewUrl: string | null
}

function errorMessage(error: unknown): string {
  return error instanceof Error
    ? error.message
    : 'Ocurrió un error inesperado. Inténtalo de nuevo.'
}

function readAgentId(message: ChatMessage): string | null {
  const agentId = message.metadata_json.agent_id
  return typeof agentId === 'string' ? agentId : null
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

interface ToolActivity {
  id: string
  name: string
  status: string
  thinkingOffset?: number
}

// Referencia estable para mensajes sin herramientas: evita romper el memo del mensaje.
const NO_TOOLS: ToolActivity[] = []

function fallbackAgentId(agents: AgentSummary[]): string {
  const mains = agents.filter((agent) => agent.agent_type === 'main' && agent.enabled)
  return mains.find((agent) => agent.name.toLowerCase() === 'plan')?.id ?? mains[0]?.id ?? ''
}

function readPersistedTool(message: ChatMessage): ToolActivity | null {
  const metadata = message.metadata_json
  const id = metadata.tool_call_id
  if (typeof id !== 'string') return null

  return {
    id,
    name: typeof metadata.tool === 'string' ? metadata.tool : 'Herramienta',
    status: typeof metadata.result === 'string' ? metadata.result : 'completed',
    thinkingOffset:
      typeof metadata.thinking_offset === 'number' ? metadata.thinking_offset : undefined,
  }
}

function readUsage(message: ChatMessage): ContextUsage | null {
  const usage = message.metadata_json.usage
  if (!isRecord(usage)) return null

  const tokens = typeof usage.tokens === 'number' ? usage.tokens : null
  const numCtx = typeof usage.num_ctx === 'number' ? usage.num_ctx : null
  const percentage =
    typeof usage.percentage === 'number'
      ? usage.percentage
      : tokens !== null && numCtx
        ? (tokens / numCtx) * 100
        : null

  return { tokens, percentage }
}

function lastMessageUsage(messages: ChatMessage[]): ContextUsage | null {
  for (let index = messages.length - 1; index >= 0; index -= 1) {
    if (messages[index].role === 'assistant') {
      const usage = readUsage(messages[index])
      if (usage) return usage
    }
  }
  return null
}

function formatTokens(tokens: number | null): string {
  if (tokens === null) return '—'
  return tokens >= 1000 ? `${(tokens / 1000).toFixed(tokens >= 10000 ? 0 : 1)}k` : String(tokens)
}

function formatBytes(size: number): string {
  if (size >= 1024 * 1024) return `${(size / (1024 * 1024)).toFixed(1)} MB`
  if (size >= 1024) return `${Math.round(size / 1024)} kB`
  return `${size} B`
}

function readAttachments(message: ChatMessage): AttachmentSummary[] {
  const raw = message.metadata_json.attachments
  if (!Array.isArray(raw)) return []
  return raw.flatMap((item) => {
    if (!isRecord(item)) return []
    if (typeof item.id !== 'string' || typeof item.filename !== 'string') return []
    return [
      {
        id: item.id,
        filename: item.filename,
        mime_type: typeof item.mime_type === 'string' ? item.mime_type : '',
        size_bytes: typeof item.size_bytes === 'number' ? item.size_bytes : 0,
      },
    ]
  })
}

function PaperclipIcon({ className = 'h-4 w-4' }: { className?: string }) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      fill="none"
      stroke="currentColor"
      viewBox="0 0 24 24"
    >
      <path
        d="M20.5 11.5 11.9 20a5.4 5.4 0 0 1-7.6-7.6l8.6-8.5a3.6 3.6 0 0 1 5.1 5.1l-8.6 8.5a1.8 1.8 0 0 1-2.5-2.5l7.9-7.8"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="1.8"
      />
    </svg>
  )
}

function AttachmentChip({
  attachment,
  onRemove,
  thumbnail,
}: {
  attachment: AttachmentSummary
  onRemove?: () => void
  thumbnail?: string | null
}) {
  return (
    <div className="flex min-w-0 max-w-[260px] items-center gap-2 rounded-[var(--radio-s)] border border-line bg-surface-raised py-1 pl-1.5 pr-1">
      {thumbnail ? (
        <img
          alt=""
          className="h-6 w-6 shrink-0 rounded-[var(--radio-s)] object-cover"
          src={thumbnail}
        />
      ) : (
        <PaperclipIcon className="h-3.5 w-3.5 shrink-0 text-muted" />
      )}
      <span className="min-w-0 flex-1 truncate text-[11px] text-text">{attachment.filename}</span>
      <span className="shrink-0 font-mono text-[10px] text-muted">
        {formatBytes(attachment.size_bytes)}
      </span>
      {onRemove && (
        <button
          aria-label={`Quitar ${attachment.filename}`}
          className="grid h-5 w-5 shrink-0 place-items-center rounded-[var(--radio-s)] text-muted transition-colors hover:bg-surface-hover hover:text-danger"
          onClick={onRemove}
          title="Quitar adjunto"
          type="button"
        >
          <svg aria-hidden="true" className="h-3 w-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path d="M6 6l12 12M18 6 6 18" strokeLinecap="round" strokeWidth="2" />
          </svg>
        </button>
      )}
    </div>
  )
}

const ChatMessageItem = memo(function ChatMessageItem({
  message,
  tools,
  isLast,
  onRegenerate,
  regenerating,
}: {
  message: ChatMessage
  tools: ToolActivity[]
  isLast: boolean
  onRegenerate: (messageId: string) => void
  regenerating: boolean
}) {
  const [thinkingOpen, setThinkingOpen] = useState(message.status === 'streaming')
  const isUser = message.role === 'user'
  const canRegenerate =
    !isUser &&
    isLast &&
    (message.status === 'completed' ||
      message.status === 'interrupted' ||
      message.status === 'error')
  const thinkingId = `thinking-${message.id}`
  const thinking = message.thinking ?? ''
  const messageAttachments = readAttachments(message)

  return (
    <article
      className={`group flex w-full gap-3 ${isUser ? 'flex-row-reverse' : 'animate-[aparece_.28s_ease-out]'}`}
    >
      {!isUser && (
        <div
          aria-label="SzAI"
          className="grid h-[30px] w-[30px] shrink-0 place-items-center rounded-[var(--radio)] bg-accent/10"
          role="img"
        >
          <img src="/LogoSz.png" alt="SzAI" className="h-[24px] w-auto" />
        </div>
      )}
      <div className={`min-w-0 ${isUser ? 'max-w-[560px]' : 'max-w-[var(--ancho-lectura)] flex-1'}`}>
        {(message.thinking || tools.length > 0) && (
          <div className="mb-2">
            <button
              aria-controls={thinkingId}
              aria-expanded={thinkingOpen}
              className="flex items-center gap-2 text-xs text-muted transition-colors hover:text-text"
              onClick={() => setThinkingOpen((open) => !open)}
              type="button"
            >
              Pensando
              <svg
                aria-hidden="true"
                className={`h-3 w-3 transition-transform ${thinkingOpen ? 'rotate-90' : ''}`}
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
              >
                <path d="m9 6 6 6-6 6" strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" />
              </svg>
            </button>
            {thinkingOpen && (
              <div
                className="mt-2 max-h-[15em] overflow-auto rounded-[var(--radio-s)] border border-line bg-thinking-bg p-2 font-mono text-xs text-muted"
                id={thinkingId}
              >
                <ThinkingTimeline thinking={thinking} tools={tools} />
              </div>
            )}
          </div>
        )}
        {isUser ? (
          <>
            {message.content && (
              <div className="whitespace-pre-wrap rounded-[var(--radio-bubble)] bg-user px-4 py-3 text-sm leading-[1.55] text-user-text">
                {message.content}
              </div>
            )}
            {messageAttachments.length > 0 && (
              <div
                aria-label="Archivos adjuntos del mensaje"
                className="mt-2 flex flex-wrap justify-end gap-2"
              >
                {messageAttachments.map((attachment) => (
                  <AttachmentChip attachment={attachment} key={attachment.id} />
                ))}
              </div>
            )}
          </>
        ) : (
          <div className="assistant-markdown text-[15px] leading-[1.62] text-assistant-text">
            {message.content ? (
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
                {message.content}
              </ReactMarkdown>
            ) : message.status === 'streaming' ? (
              <div aria-label="El asistente está pensando" className="flex h-7 items-center gap-1" role="status">
                {[0, 1, 2].map((bubble) => (
                  <span
                    className="h-2 w-2 animate-[burbuja_1s_ease-in-out_infinite] rounded-full bg-loading-dot"
                    key={bubble}
                    style={{ animationDelay: `${bubble * 0.15}s` }}
                  />
                ))}
              </div>
            ) : message.status === 'interrupted' ? (
              <p className="text-sm text-muted">La respuesta se interrumpió.</p>
            ) : message.status === 'error' ? (
              <p className="text-sm text-danger">No se pudo completar la respuesta.</p>
            ) : null}
          </div>
        )}
        {!isUser && (message.content || message.status !== 'streaming') && (
          <div className="mt-2 flex items-center gap-3 text-[11px] text-muted">
            {typeof message.metadata_json.agent_name === 'string' && (
              <span>{message.metadata_json.agent_name}</span>
            )}
            {message.model && <span>{message.model}</span>}
            {canRegenerate && (
              <button
                aria-label="Regenerar respuesta"
                className="grid h-6 w-6 shrink-0 place-items-center rounded-[var(--radio-s)] opacity-0 transition-opacity hover:bg-surface-hover hover:text-text focus:opacity-100 group-hover:opacity-100"
                disabled={regenerating}
                onClick={() => onRegenerate(message.id)}
                title="Regenerar respuesta"
                type="button"
              >
                <svg aria-hidden="true" className="h-3.5 w-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.8" />
                  <path d="M3 3v5h5" strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.8" />
                </svg>
              </button>
            )}
          </div>
        )}
      </div>
    </article>
  )
})

function ChatPage({ chatId }: { chatId?: string }) {
  const navigate = useNavigate()
  const location = useLocation()
  const { refreshChats, workspaceId, notifyContextRefresh, liveTools, recordLiveTool } =
    useOutletContext<ChatOutletContext>()
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [models, setModels] = useState<ProviderModel[]>([])
  const [agents, setAgents] = useState<AgentSummary[]>([])
  const [selectedModelId, setSelectedModelId] = useState(
    () => window.localStorage.getItem(MODEL_SELECTION_STORAGE_KEY) ?? '',
  )
  const [selectedAgentId, setSelectedAgentId] = useState('')
  const [draft, setDraft] = useState('')
  const [attachments, setAttachments] = useState<PendingAttachment[]>([])
  const [uploadingAttachments, setUploadingAttachments] = useState(false)
  const [usage, setUsage] = useState<ContextUsage | null>(null)
  const [usageModelId, setUsageModelId] = useState<string | null>(null)
  const [loadedMessagesChatId, setLoadedMessagesChatId] = useState<string | null>(null)
  const [isStreaming, setIsStreaming] = useState(false)
  const [modelPickerOpen, setModelPickerOpen] = useState(false)
  const [agentPickerOpen, setAgentPickerOpen] = useState(false)
  const [toast, setToast] = useState<Toast | null>(null)
  const [approval, setApproval] = useState<ApprovalRequest | null>(null)
  const [agentTools, setAgentTools] = useState<ToolSummary[]>([])
  const [agentDraft, setAgentDraft] = useState<AgentConfigValue | null>(null)
  const [agentDraftType, setAgentDraftType] = useState<AgentType>('specialized')
  const [agentDetailsOpen, setAgentDetailsOpen] = useState(false)
  const [resolvingApproval, setResolvingApproval] = useState(false)
  const [regenerating, setRegenerating] = useState(false)
  const [activeRootRunId, setActiveRootRunId] = useState<string | null>(null)
  const abortControllerRef = useRef<AbortController | null>(null)
  const attachmentsInputRef = useRef<HTMLInputElement>(null)
  const pendingMessageCounterRef = useRef(0)
  const thinkingLengthRef = useRef<Record<string, number>>({})
  const agentDraftRequestRef = useRef(0)
  const agentsRef = useRef<AgentSummary[]>([])
  const pendingStreamRef = useRef<{ messageId: string; content: string; thinking: string } | null>(
    null,
  )
  const streamFrameRef = useRef<number | null>(null)
  const regenerateHandlerRef = useRef<(messageId: string) => void>(() => undefined)

  const messagesLoading = Boolean(chatId && loadedMessagesChatId !== chatId)
  const mainAgents = agents.filter((agent) => agent.agent_type === 'main' && agent.enabled)
  const modelGroups = useMemo(() => {
    const groups = new Map<
      string,
      { name: string; models: ProviderModel[] }
    >()
    for (const model of models) {
      const group = groups.get(model.provider_id)
      if (group) {
        group.models.push(model)
      } else {
        groups.set(model.provider_id, {
          name: model.provider_name ?? 'Otros proveedores',
          models: [model],
        })
      }
    }

    return Array.from(groups, ([providerId, group]) => ({
      providerId,
      name: group.name,
      models: [...group.models].sort((a, b) => a.model.localeCompare(b.model)),
    })).sort((a, b) => a.name.localeCompare(b.name, 'es'))
  }, [models])
  const selectedModel = models.find((model) => model.id === selectedModelId)
  const selectedAgent = mainAgents.find((agent) => agent.id === selectedAgentId)
  const visibleMessages = useMemo(
    () => messages.filter((message) => message.role === 'user' || message.role === 'assistant'),
    [messages],
  )
  const toolsByAssistant = useMemo(() => {
    const assistantByRun = new Map<string, string>()
    for (const message of messages) {
      if (message.role !== 'assistant') continue
      const runId = message.metadata_json.agent_run_id
      if (typeof runId === 'string') assistantByRun.set(runId, message.id)
    }

    const tools = new Map<string, ToolActivity[]>()
    for (const message of messages) {
      if (message.role !== 'tool') continue
      const runId = message.metadata_json.agent_run_id
      if (typeof runId !== 'string') continue
      const assistantId = assistantByRun.get(runId)
      if (!assistantId) continue
      const tool = readPersistedTool(message)
      if (!tool) continue
      tools.set(assistantId, [...(tools.get(assistantId) ?? []), tool])
    }
    return tools
  }, [messages])
  const activeTools = useMemo(
    () =>
      (activeRootRunId ? liveTools[activeRootRunId] ?? [] : []).map((tool) => ({
        id: tool.toolCallId,
        name: tool.name,
        status: tool.status,
        thinkingOffset: tool.thinkingOffset,
      })),
    [activeRootRunId, liveTools],
  )

  useEffect(() => {
    let active = true
    void listModels()
      .then((availableModels) => {
        if (!active) return
        setModels(availableModels)
        setSelectedModelId((current) => {
          const selected =
            availableModels.find((model) => model.id === current)?.id ??
            availableModels[0]?.id ??
            ''
          if (selected) window.localStorage.setItem(MODEL_SELECTION_STORAGE_KEY, selected)
          return selected
        })
      })
      .catch((error: unknown) => {
        if (active) setToast({ kind: 'error', message: errorMessage(error) })
      })
    void listAgents()
      .then((availableAgents) => {
        if (!active) return
        agentsRef.current = availableAgents
        setAgents(availableAgents)
        const enabledMainAgents = availableAgents.filter(
          (agent) => agent.agent_type === 'main' && agent.enabled,
        )
        setSelectedAgentId((current) => {
          if (current && enabledMainAgents.some((agent) => agent.id === current)) return current
          return (
            enabledMainAgents.find((agent) => agent.name.toLowerCase() === 'plan')?.id ??
            enabledMainAgents[0]?.id ??
            ''
          )
        })
      })
      .catch((error: unknown) => {
        if (active) setToast({ kind: 'error', message: errorMessage(error) })
      })
    void listAgentPermissions()
      .then((permissions) => {
        if (active) {
          setAgentTools(permissions.tools)
        }
      })
      .catch(() => {
        // El catálogo solo ayuda a editar permisos; la aprobación sigue disponible.
        if (active) {
          setAgentTools([])
        }
      })
    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    if (!chatId) return

    let active = true
    void listMessages(chatId)
      .then((loadedMessages) => {
        if (!active) return
        setMessages(loadedMessages)
        setUsage(lastMessageUsage(loadedMessages))
        const previousAgentId = loadedMessages
          .slice()
          .reverse()
          .find((message) => message.role === 'assistant')
        setUsageModelId(previousAgentId?.model ?? null)
        setSelectedAgentId(
          previousAgentId
            ? readAgentId(previousAgentId) ?? fallbackAgentId(agentsRef.current)
            : fallbackAgentId(agentsRef.current),
        )
      })
      .catch((error: unknown) => {
        if (active) {
          setToast({ kind: 'error', message: errorMessage(error) })
          setMessages([])
        }
      })
      .finally(() => {
        if (active) setLoadedMessagesChatId(chatId)
      })

    return () => {
      active = false
    }
  }, [chatId])

  useEffect(() => {
    const incoming = (
      location.state as { pendingAttachment?: AttachmentSummary } | null
    )?.pendingAttachment
    if (!incoming) return

    if (attachments.some((attachment) => attachment.id === incoming.id)) {
      navigate(`${location.pathname}${location.search}`, { replace: true, state: null })
      return
    }
    if (attachments.length >= MAX_ATTACHMENTS) {
      setToast({
        kind: 'warning',
        message: `Puedes adjuntar hasta ${MAX_ATTACHMENTS} archivos por mensaje.`,
      })
    } else {
      setAttachments((current) => [...current, { ...incoming, previewUrl: null }])
    }
    navigate(`${location.pathname}${location.search}`, { replace: true, state: null })
  }, [attachments, location.pathname, location.search, location.state, navigate])

  const { ref: messagesScrollRef, onScroll: handleMessagesScroll } =
    useStickToBottom<HTMLElement>(messages)

  useEffect(() => {
    if (!toast) return
    const timer = window.setTimeout(() => setToast(null), 5000)
    return () => window.clearTimeout(timer)
  }, [toast])

  useEffect(() => () => abortControllerRef.current?.abort(), [])

  async function reloadMessages(id: string) {
    try {
      const loadedMessages = await listMessages(id)
      setMessages(loadedMessages)
      setUsage(lastMessageUsage(loadedMessages))
      setLoadedMessagesChatId(id)
      const previousAssistant = loadedMessages
        .slice()
        .reverse()
        .find((message) => message.role === 'assistant')
      if (previousAssistant) {
        setUsageModelId(previousAssistant.model)
        setSelectedAgentId(readAgentId(previousAssistant) ?? fallbackAgentId(agentsRef.current))
      } else {
        setUsageModelId(null)
      }
    } catch (error) {
      setToast({ kind: 'error', message: errorMessage(error) })
    }
  }

  function loadAgentDraft(request: Extract<ApprovalRequest, { kind: 'agent' }>) {
    const requestId = agentDraftRequestRef.current + 1
    agentDraftRequestRef.current = requestId

    if (request.action === 'delete') {
      setAgentDraft(null)
      return
    }

    const proposed = request.agent ?? {}
    if (request.action === 'create' || !request.agentId) {
      setAgentDraftType('specialized')
      setAgentDraft(mergeAgentConfig(EMPTY_AGENT_CONFIG, proposed))
      return
    }

    setAgentDraft(null)
    void getAgent(request.agentId)
      .then((current) => {
        if (agentDraftRequestRef.current !== requestId) return
        setAgentDraftType(current.agent_type)
        setAgentDraft(mergeAgentConfig(agentConfigFrom(current), proposed))
      })
      .catch((error: unknown) => {
        if (agentDraftRequestRef.current !== requestId) return
        setToast({ kind: 'error', message: errorMessage(error) })
        setAgentDraft(mergeAgentConfig(EMPTY_AGENT_CONFIG, proposed))
      })
  }

  // Agrupa tokens y pensamiento en un frame para no renderizar por carácter.
  const flushStreamChunks = useCallback(() => {
    streamFrameRef.current = null
    const pending = pendingStreamRef.current
    if (!pending) return
    pendingStreamRef.current = null
    setMessages((current) =>
      current.map((message) =>
        message.id === pending.messageId
          ? {
              ...message,
              content: message.content + pending.content,
              thinking: pending.thinking
                ? (message.thinking ?? '') + pending.thinking
                : message.thinking,
            }
          : message,
      ),
    )
  }, [])

  const queueStreamChunk = useCallback(
    (messageId: string, chunk: { content?: string; thinking?: string }) => {
      const previous = pendingStreamRef.current
      if (previous && previous.messageId !== messageId) flushStreamChunks()
      const current = pendingStreamRef.current
      const pending = current && current.messageId === messageId ? current : null
      pendingStreamRef.current = {
        messageId,
        content: (pending?.content ?? '') + (chunk.content ?? ''),
        thinking: (pending?.thinking ?? '') + (chunk.thinking ?? ''),
      }
      if (streamFrameRef.current === null) {
        streamFrameRef.current = window.requestAnimationFrame(flushStreamChunks)
      }
    },
    [flushStreamChunks],
  )

  useEffect(() => {
    regenerateHandlerRef.current = (messageId) => void regenerate(messageId)
  })

  const handleRegenerate = useCallback(
    (messageId: string) => regenerateHandlerRef.current(messageId),
    [],
  )

  function handleStreamEvent(messageId: string, event: ChatStreamEvent) {
    if (event.event === 'agent_run') {
      notifyContextRefresh()
      if (event.data.parent_run_id == null && typeof event.data.id === 'string') {
        setActiveRootRunId(event.data.id)
      }
    } else if (event.event === 'tool') {
      notifyContextRefresh()
      if (
        typeof event.data.tool_call_id === 'string' &&
        typeof event.data.name === 'string'
      ) {
        recordLiveTool({
          runId: String(event.data.run_id ?? ''),
          toolCallId: event.data.tool_call_id,
          name: event.data.name,
          status: typeof event.data.status === 'string' ? event.data.status : 'running',
          arguments:
            typeof event.data.arguments === 'string' ? event.data.arguments : undefined,
          result: event.data.result,
          ...(event.data.status === 'running'
            ? { thinkingOffset: thinkingLengthRef.current[messageId] ?? 0 }
            : {}),
        })
      }
    }
    if (event.event === 'token' && typeof event.data.content === 'string') {
      queueStreamChunk(messageId, { content: event.data.content })
    } else if (event.event === 'thinking' && typeof event.data.content === 'string') {
      queueStreamChunk(messageId, { thinking: event.data.content })
      thinkingLengthRef.current[messageId] =
        (thinkingLengthRef.current[messageId] ?? 0) + event.data.content.length
    } else if (event.event === 'uso') {
      const tokens = typeof event.data.tokens === 'number' ? event.data.tokens : null
      const percentage =
        typeof event.data.percentage === 'number'
          ? event.data.percentage
          : tokens !== null && selectedModel?.num_ctx
            ? (tokens / selectedModel.num_ctx) * 100
            : null
      setUsage({ tokens, percentage })
      setUsageModelId(selectedModel?.id ?? null)
    } else if (event.event === 'aprobacion') {
      const request = readApprovalRequest(event.data)
      if (request) {
        setApproval(request)
        if (request.kind === 'agent') {
          setAgentDetailsOpen(false)
          loadAgentDraft(request)
        }
        setModelPickerOpen(false)
        setAgentPickerOpen(false)
      } else {
        setToast({
          kind: 'error',
          message: 'El backend envió una solicitud de aprobación desconocida o no válida.',
        })
      }
    } else if (
      (event.event === 'aviso' || event.event === 'error') &&
      typeof event.data.mensaje === 'string'
    ) {
      setToast({
        kind: event.event === 'error' ? 'error' : 'warning',
        message: event.data.mensaje,
      })
    } else if (event.event === 'error' && typeof event.data.message === 'string') {
      setToast({ kind: 'error', message: event.data.message })
    }
  }

  async function resolveApproval(approved: boolean) {
    if (!approval || resolvingApproval) return

    const editedAgent =
      approval.kind === 'agent' && approval.action !== 'delete' && agentDraft
        ? agentConfigToPayload(agentDraft, agentDraftType)
        : undefined

    setResolvingApproval(true)
    try {
      await decideAuthorization(
        approval.authorizationId,
        approval.kind,
        approved,
        approved ? editedAgent : undefined,
      )
      setApproval(null)
      setToast({
        kind: 'success',
        message: approvalResultMessage(approval, approved),
      })
    } catch (error) {
      setToast({ kind: 'error', message: errorMessage(error) })
    } finally {
      setResolvingApproval(false)
    }
  }

  async function runStream(
    id: string,
    messageId: string,
    stream: (onEvent: (event: ChatStreamEvent) => void, signal: AbortSignal) => Promise<void>,
  ) {
    const controller = new AbortController()
    abortControllerRef.current = controller
    thinkingLengthRef.current[messageId] = 0
    pendingStreamRef.current = null
    if (streamFrameRef.current !== null) {
      window.cancelAnimationFrame(streamFrameRef.current)
      streamFrameRef.current = null
    }
    setActiveRootRunId(null)
    setIsStreaming(true)
    try {
      await stream((event) => handleStreamEvent(messageId, event), controller.signal)
    } catch (error) {
      if (!controller.signal.aborted) {
        setToast({ kind: 'error', message: errorMessage(error) })
      }
    } finally {
      abortControllerRef.current = null
      if (streamFrameRef.current !== null) {
        window.cancelAnimationFrame(streamFrameRef.current)
        streamFrameRef.current = null
      }
      flushStreamChunks()
      setIsStreaming(false)
      setApproval(null)
      setResolvingApproval(false)
      setRegenerating(false)
      await reloadMessages(id)
      void refreshChats()
      notifyContextRefresh()
      if (!chatId) navigate(`/chat/${id}`, { replace: true })
    }
  }

  async function attachFiles(files: FileList | null) {
    if (!files || files.length === 0) return
    const available = MAX_ATTACHMENTS - attachments.length
    if (available <= 0) {
      setToast({
        kind: 'warning',
        message: `Puedes adjuntar hasta ${MAX_ATTACHMENTS} archivos por mensaje.`,
      })
      return
    }
    setUploadingAttachments(true)
    try {
      const seen = new Set(attachments.map((attachment) => attachment.id))
      for (const file of Array.from(files).slice(0, available)) {
        const uploaded = await uploadAttachment(file)
        if (seen.has(uploaded.id)) continue
        seen.add(uploaded.id)
        setAttachments((current) => [
          ...current,
          {
            ...uploaded,
            previewUrl: uploaded.mime_type.startsWith('image/')
              ? URL.createObjectURL(file)
              : null,
          },
        ])
      }
    } catch (error) {
      setToast({ kind: 'error', message: errorMessage(error) })
    } finally {
      setUploadingAttachments(false)
    }
  }

  function removeAttachment(attachment: PendingAttachment) {
    if (attachment.previewUrl) URL.revokeObjectURL(attachment.previewUrl)
    setAttachments((current) => current.filter((item) => item.id !== attachment.id))
    // Si el borrado falla el archivo queda huérfano en el servidor; la interfaz no se bloquea.
    void deleteAttachment(attachment.id).catch(() => undefined)
  }

  function clearAttachments() {
    for (const attachment of attachments) {
      if (attachment.previewUrl) URL.revokeObjectURL(attachment.previewUrl)
    }
    setAttachments([])
  }

  async function sendMessage() {
    const content = draft.trim()
    const pendingAttachments: AttachmentSummary[] = attachments.map(
      ({ id, filename, mime_type, size_bytes }) => ({ id, filename, mime_type, size_bytes }),
    )
    if (
      (!content && pendingAttachments.length === 0) ||
      isStreaming ||
      messagesLoading ||
      !selectedModel ||
      !selectedAgentId
    )
      return

    try {
      const chat =
        chatId
          ? { id: chatId }
          : await createChat(
              (content || pendingAttachments[0].filename).slice(0, 80),
              workspaceId,
            )
      pendingMessageCounterRef.current += 1
      const messageId = `pending-${pendingMessageCounterRef.current}`
      const createdAt = new Date().toISOString()
      const pendingUser: ChatMessage = {
        id: `${messageId}-user`,
        chat_id: chat.id,
        role: 'user',
        content,
        status: 'completed',
        thinking: null,
        model: selectedModel.id,
        metadata_json: pendingAttachments.length
          ? { attachments: pendingAttachments }
          : {},
        created_at: createdAt,
      }
      const pendingAssistant: ChatMessage = {
        id: messageId,
        chat_id: chat.id,
        role: 'assistant',
        content: '',
        status: 'streaming',
        thinking: null,
        model: selectedModel.id,
        metadata_json: { agent_name: selectedAgent?.name },
        created_at: createdAt,
      }
      setMessages((current) => [...current, pendingUser, pendingAssistant])
      setDraft('')
      clearAttachments()
      // Keep the last usage visible while the new response is generated.
      setUsageModelId(selectedModel.id)
      await runStream(chat.id, messageId, (onEvent, signal) =>
        streamChat(
          chat.id,
          {
            content,
            model: selectedModel.id,
            agent_id: selectedAgentId,
            attachment_ids: pendingAttachments.map((attachment) => attachment.id),
            ...(selectedModel.num_ctx ? { num_ctx: selectedModel.num_ctx } : {}),
          },
          onEvent,
          signal,
        ),
      )
    } catch (error) {
      setToast({ kind: 'error', message: errorMessage(error) })
    }
  }

  async function regenerate(messageId: string) {
    if (!chatId || !selectedModel || !selectedAgentId || isStreaming) return
    setMessages((current) =>
      current.map((message) =>
        message.id === messageId
          ? { ...message, content: '', thinking: null, status: 'streaming' }
          : message,
      ),
    )
    setRegenerating(true)
    await runStream(chatId, messageId, (onEvent, signal) =>
      regenerateChatMessage(
        chatId,
        messageId,
        {
          model: selectedModel.id,
          agent_id: selectedAgentId,
          ...(selectedModel.num_ctx ? { num_ctx: selectedModel.num_ctx } : {}),
        },
        onEvent,
        signal,
      ),
    )
  }

  const usageContextLength =
    models.find((model) => model.id === usageModelId)?.num_ctx ??
    models.find((model) => model.id === usageModelId)?.context_length ??
    null
  const usagePercentage =
    usage?.percentage ??
    (usage?.tokens !== null && usage?.tokens !== undefined && usageContextLength
      ? (usage.tokens / usageContextLength) * 100
      : null)
  const usageColor =
    usagePercentage !== null
      ? usagePercentage >= 80
        ? 'text-danger'
        : usagePercentage >= 50
          ? 'text-warn'
          : 'text-accent-strong'
      : 'text-muted'
  const agentApprovalReady =
    approval?.kind !== 'agent' || approval.action === 'delete' || agentDraft !== null

  return (
    <main className="flex h-full min-h-0 min-w-0 flex-1 flex-col px-[var(--pad-panel)]">
      <section
        aria-label="Mensajes de la conversación"
        className="mx-auto flex min-h-0 w-full max-w-[var(--ancho-composer)] flex-1 flex-col gap-6 overflow-y-auto py-6"
        key={chatId ?? 'sin-chat'}
        onScroll={handleMessagesScroll}
        ref={messagesScrollRef}
      >
        {messagesLoading ? (
          <div className="grid flex-1 place-items-center text-sm text-muted" role="status">
            Cargando conversación…
          </div>
        ) : visibleMessages.length === 0 ? (
          <div className="grid flex-1 content-center justify-items-center gap-3 px-6 text-center">
            <h2 className="font-serif text-[clamp(24px,3vw,32px)] font-medium">
              ¿En qué puedo ayudarte?
            </h2>
            <p className="max-w-[440px] text-sm leading-relaxed text-muted">
              Escribe un mensaje para comenzar la conversación con {selectedAgent?.name ?? 'Plan'}.
            </p>
          </div>
        ) : (
          visibleMessages.map((message, index) => (
            <ChatMessageItem
              isLast={index === visibleMessages.length - 1}
              key={message.id}
              message={message}
              onRegenerate={handleRegenerate}
              regenerating={regenerating}
              tools={
                message.status === 'streaming'
                  ? activeTools
                  : toolsByAssistant.get(message.id) ?? NO_TOOLS
              }
            />
          ))
        )}
      </section>

      <section className="relative mx-auto mb-6 w-full max-w-[var(--ancho-composer)] shrink-0">
        {approval && (
          <div
            aria-label="Aprobación pendiente"
            className="mb-2 grid gap-3 rounded-[var(--radio)] border border-line bg-surface-raised p-3"
            role="group"
          >
            <div className="grid gap-1">
              <p className="text-xs font-semibold text-text">{approvalTitle(approval)}</p>
              {approval.kind === 'command' && (
                <>
                  <pre className="max-h-40 select-text overflow-auto whitespace-pre-wrap break-words rounded-[var(--radio-s)] bg-pre-bg p-2 font-mono text-sm text-pre-text">
                    {approval.command}
                  </pre>
                  <p className="font-mono text-[11px] text-muted">
                    Directorio: {approval.cwd}
                  </p>
                  {approval.background && (
                    <p className="text-xs text-info">
                      Se ejecutará en segundo plano y seguirá corriendo después de responder.
                    </p>
                  )}
                  <p className="text-xs text-warn">
                    La aprobación aplica solo a este comando exacto.
                  </p>
                </>
              )}
              {approval.kind === 'delete_file' && (
                <>
                  <p className="text-[11px] text-muted">Ruta a eliminar:</p>
                  <pre className="max-h-40 select-text overflow-auto whitespace-pre-wrap break-words rounded-[var(--radio-s)] bg-pre-bg p-2 font-mono text-sm text-pre-text">
                    {approval.path}
                  </pre>
                  <p className="text-xs text-warn">
                    La aprobación aplica solo a la ruta indicada.
                  </p>
                </>
              )}
              {approval.kind === 'agent' && (
                <>
                  <p className="text-sm text-text">
                    Agente:{' '}
                    {approval.agent?.name ||
                      agents.find((agent) => agent.id === approval.agentId)?.name ||
                      approval.agentId ||
                      'Nuevo agente propuesto'}
                  </p>
                  {approval.action !== 'delete' && (
                    <div
                      className="max-h-[45vh] overflow-y-auto pr-1"
                      hidden={!agentDetailsOpen}
                      id="agent-approval-details"
                    >
                      {agentDraft ? (
                        <AgentConfigForm
                          onChange={setAgentDraft}
                          tools={agentTools}
                          value={agentDraft}
                        />
                      ) : (
                        <p className="text-xs text-muted">Cargando configuración del agente…</p>
                      )}
                    </div>
                  )}
                  <p className="text-xs text-warn">
                    {approval.action === 'delete'
                      ? 'La aprobación aplica solo a esta operación del agente.'
                      : 'Puedes ajustar la configuración antes de aprobar. La aprobación aplica solo a esta operación del agente.'}
                  </p>
                </>
              )}
            </div>
            <div className="flex justify-end gap-2">
              <button
                className="h-8 rounded-[var(--radio-s)] border border-line px-3 text-xs text-muted transition-colors hover:border-danger/50 hover:text-danger disabled:cursor-not-allowed disabled:opacity-50"
                disabled={resolvingApproval}
                onClick={() => void resolveApproval(false)}
                type="button"
              >
                Denegar
              </button>
              {approval.kind === 'agent' && approval.action !== 'delete' && (
                <button
                  aria-controls="agent-approval-details"
                  aria-expanded={agentDetailsOpen}
                  className="h-8 rounded-[var(--radio-s)] border border-line px-3 text-xs text-muted transition-colors hover:bg-surface-hover hover:text-text"
                  onClick={() => setAgentDetailsOpen((open) => !open)}
                  type="button"
                >
                  {agentDetailsOpen ? 'Ocultar detalles' : 'Detalles'}
                </button>
              )}
              <button
                className="h-8 rounded-[var(--radio-s)] bg-accent px-3 text-xs font-semibold text-send-text transition-colors hover:bg-send-hover disabled:cursor-not-allowed disabled:opacity-50"
                disabled={resolvingApproval || !agentApprovalReady}
                onClick={() => void resolveApproval(true)}
                type="button"
              >
                Aprobar
              </button>
            </div>
          </div>
        )}
        <div
          aria-label="Modelos disponibles"
          className="absolute bottom-full left-0 z-10 mb-2 max-h-64 w-64 overflow-y-auto rounded-[var(--radio-s)] border border-line bg-surface-raised p-1 shadow-xl"
          hidden={!modelPickerOpen}
          id="model-picker"
          role="listbox"
        >
          {models.length === 0 ? (
            <p className="px-3 py-2 text-xs text-muted">No hay modelos disponibles.</p>
          ) : (
            modelGroups.map((group) => (
              <div
                aria-labelledby={`model-provider-${group.providerId}`}
                key={group.providerId}
                role="group"
              >
                <p
                  className="bg-bg px-3 pb-1 pt-2 text-[10px] font-bold uppercase tracking-[.1em] text-text"
                  id={`model-provider-${group.providerId}`}
                >
                  {group.name}:
                </p>
                {group.models.map((model) => (
                  <button
                    aria-selected={model.id === selectedModelId}
                    className="flex min-h-8 w-full items-center rounded-[var(--radio-s)] px-3 text-left text-xs text-muted hover:bg-surface-hover hover:text-text aria-selected:bg-surface-hover aria-selected:text-accent"
                    key={model.id}
                    onClick={() => {
                      setSelectedModelId(model.id)
                      window.localStorage.setItem(MODEL_SELECTION_STORAGE_KEY, model.id)
                      setModelPickerOpen(false)
                    }}
                    role="option"
                    type="button"
                  >
                    {model.model}
                  </button>
                ))}
              </div>
            ))
          )}
        </div>
        <div
          aria-label="Agentes principales disponibles"
          className="absolute bottom-full left-0 z-10 mb-2 max-h-64 w-64 overflow-y-auto rounded-[var(--radio-s)] border border-line bg-surface-raised p-1 shadow-xl"
          hidden={!agentPickerOpen}
          id="agent-picker"
          role="listbox"
        >
          {mainAgents.length === 0 ? (
            <p className="px-3 py-2 text-xs text-muted">No hay agentes principales disponibles.</p>
          ) : (
            mainAgents.map((agent) => (
              <button
                aria-selected={agent.id === selectedAgentId}
                className="grid min-h-8 w-full rounded-[var(--radio-s)] px-3 py-1 text-left text-xs text-muted hover:bg-surface-hover hover:text-text aria-selected:bg-surface-hover aria-selected:text-accent"
                key={agent.id}
                onClick={() => {
                  setSelectedAgentId(agent.id)
                  setAgentPickerOpen(false)
                }}
                role="option"
                type="button"
              >
                <span>{agent.name}</span>
                {agent.specialty && <span className="text-[10px] text-muted">{agent.specialty}</span>}
              </button>
            ))
          )}
        </div>
        <div className="grid gap-2 rounded-[var(--radio-composer)] border border-line bg-surface p-3 shadow-[0_14px_35px_rgba(0,0,0,.2)] transition-colors focus-within:border-accent/50 focus-within:ring-4 focus-within:ring-accent/5">
          {(attachments.length > 0 || uploadingAttachments) && (
            <div
              aria-label="Archivos adjuntos del mensaje nuevo"
              className="flex flex-wrap gap-2"
            >
              {attachments.map((attachment) => (
                <AttachmentChip
                  attachment={attachment}
                  key={attachment.id}
                  onRemove={() => removeAttachment(attachment)}
                  thumbnail={attachment.previewUrl}
                />
              ))}
              {uploadingAttachments && (
                <span className="self-center text-[11px] text-muted" role="status">
                  Subiendo…
                </span>
              )}
            </div>
          )}
          <textarea
            aria-label="Escribe tu mensaje"
            className="min-h-[32px] max-h-[200px] resize-y border-0 bg-transparent px-1 py-1 text-sm text-text outline-none placeholder:text-placeholder"
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
                event.preventDefault()
                void sendMessage()
              }
            }}
            placeholder="Escribe tu mensaje…"
            rows={1}
            value={draft}
          />
          <div className="flex items-center justify-between gap-3 border-t border-line pt-2">
            <div className="flex min-w-0 items-center gap-2">
              <input
                accept={ATTACHMENT_ACCEPT}
                className="hidden"
                id="attachment-input"
                multiple
                onChange={(event) => {
                  void attachFiles(event.target.files)
                  event.target.value = ''
                }}
                ref={attachmentsInputRef}
                type="file"
              />
              <button
                aria-label="Adjuntar archivos"
                className="grid h-8 w-8 shrink-0 place-items-center rounded-[var(--radio-s)] text-muted transition-colors hover:bg-surface-hover hover:text-text disabled:cursor-not-allowed disabled:opacity-50"
                disabled={isStreaming || attachments.length >= MAX_ATTACHMENTS}
                onClick={() => attachmentsInputRef.current?.click()}
                title="Adjuntar archivos"
                type="button"
              >
                <PaperclipIcon />
              </button>
              <span aria-hidden="true" className="h-4 border-l border-line" />
              <button
                aria-controls="model-picker"
                aria-expanded={modelPickerOpen}
                className="flex h-8 min-w-0 items-center gap-2 rounded-[var(--radio-s)] px-2 text-xs text-muted transition-colors hover:text-text focus-visible:outline"
                disabled={models.length === 0 || isStreaming}
                onClick={() => {
                  setModelPickerOpen((open) => !open)
                  setAgentPickerOpen(false)
                }}
                type="button"
              >
                <svg aria-hidden="true" className="h-3.5 w-3.5 shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <rect height="12" rx="2" strokeWidth="1.8" width="16" x="4" y="7" />
                  <path d="M9 11h.01M15 11h.01M9 15h6" strokeLinecap="round" strokeWidth="1.8" />
                </svg>
                <span className="max-w-36 truncate">
                  {selectedModel?.model ?? (models.length ? 'Seleccionar modelo' : 'Sin modelos')}
                </span>
                <svg aria-hidden="true" className="h-3.5 w-3.5 shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path d="m7 10 5 5 5-5" strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" />
                </svg>
              </button>
              <span aria-hidden="true" className="h-4 border-l border-line" />
              <button
                aria-controls="agent-picker"
                aria-expanded={agentPickerOpen}
                className="flex h-8 min-w-0 items-center gap-2 rounded-[var(--radio-s)] px-2 text-xs text-muted transition-colors hover:text-text focus-visible:outline"
                disabled={mainAgents.length === 0 || isStreaming}
                onClick={() => {
                  setAgentPickerOpen((open) => !open)
                  setModelPickerOpen(false)
                }}
                type="button"
              >
                <svg aria-hidden="true" className="h-3.5 w-3.5 shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <rect height="12" rx="2" strokeWidth="1.8" width="14" x="5" y="9" />
                  <path d="M12 9V5H9M2 14h3M19 14h3M9 14v2M15 14v2" strokeLinecap="round" strokeWidth="1.8" />
                </svg>
                <span className="max-w-24 truncate">{selectedAgent?.name ?? 'Sin agentes'}</span>
                <svg aria-hidden="true" className="h-3.5 w-3.5 shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path d="m7 10 5 5 5-5" strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" />
                </svg>
              </button>
            </div>
            <div className="flex shrink-0 items-center gap-3">
              <span className={`font-mono text-[11px] ${usageColor}`} title="Uso del contexto">
                {formatTokens(usage?.tokens ?? null)} (
                {usagePercentage === null
                  ? '—'
                  : `${Math.round(usagePercentage)}%`}
                )
              </span>
              {isStreaming ? (
                <button
                  aria-label="Detener respuesta"
                  className="grid h-9 w-9 place-items-center rounded-[var(--radio-s)] border border-line bg-surface-raised text-text transition-colors hover:bg-surface-hover"
                  onClick={() => abortControllerRef.current?.abort()}
                  type="button"
                >
                  <svg aria-hidden="true" className="h-4 w-4" fill="currentColor" viewBox="0 0 24 24">
                    <rect height="10" rx="1" width="10" x="7" y="7" />
                  </svg>
                </button>
              ) : (
                <button
                  aria-label="Enviar mensaje"
                  className="grid h-9 w-9 place-items-center rounded-[var(--radio-s)] bg-accent text-send-text transition-colors hover:bg-send-hover disabled:cursor-not-allowed disabled:opacity-50"
                  disabled={
                    (!draft.trim() && attachments.length === 0) ||
                    !selectedModel ||
                    !selectedAgentId ||
                    messagesLoading ||
                    uploadingAttachments
                  }
                  onClick={() => void sendMessage()}
                  type="button"
                >
                  <svg aria-hidden="true" className="h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path d="m5 12 14-7-4 14-3-6-7-1Z" strokeLinejoin="round" strokeWidth="1.8" />
                    <path d="m12 13 7-8" strokeLinecap="round" strokeWidth="1.8" />
                  </svg>
                </button>
              )}
            </div>
          </div>
        </div>
      </section>
      {toast && (
        <div
          aria-live={toast.kind === 'error' ? 'assertive' : 'polite'}
          className={`fixed bottom-5 right-5 z-20 max-w-[min(420px,calc(100vw-40px))] rounded-[var(--radio)] border border-line px-4 py-3 text-sm shadow-xl ${
            toast.kind === 'error'
              ? 'bg-toast-error-bg text-toast-error-text'
              : toast.kind === 'warning'
                ? 'bg-surface-raised text-warn'
                : 'bg-surface-raised text-accent'
          }`}
          role={toast.kind === 'error' ? 'alert' : 'status'}
        >
          {toast.message}
        </div>
      )}
    </main>
  )
}

export default ChatPage
