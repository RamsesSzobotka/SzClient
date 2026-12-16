import { apiJson, apiRequest } from './client'

export interface ChatSummary {
  id: string
  title: string
  workspace_id: string | null
  updated_at: string
}

export interface ChatMessage {
  id: string
  chat_id: string
  role: string
  content: string
  status: string
  thinking: string | null
  model: string | null
  metadata_json: Record<string, unknown>
  created_at: string
}

export interface AgentRun {
  id: string
  agent_id: string | null
  agent_name: string
  chat_id: string
  parent_run_id: string | null
  status: string
  task: string
  result: string | null
  error: string | null
  thinking: string | null
  started_at: string
  finished_at: string | null
  duration_ms: number | null
}

export interface ChatStreamPayload {
  content: string
  model: string
  agent_id: string
  attachment_ids?: string[]
  num_ctx?: number
}

export interface ChatStreamEvent {
  event: string
  data: Record<string, unknown>
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function emitEvent(frame: string, onEvent: (event: ChatStreamEvent) => void) {
  let event = 'message'
  const data: string[] = []

  for (const line of frame.replace(/\r/g, '').split('\n')) {
    if (line.startsWith('event:')) {
      event = line.slice('event:'.length).trim()
    } else if (line.startsWith('data:')) {
      data.push(line.slice('data:'.length).trimStart())
    }
  }

  if (data.length === 0) return

  const parsed: unknown = JSON.parse(data.join('\n'))
  if (!isRecord(parsed)) {
    throw new Error('El backend envió un evento de chat no válido.')
  }
  onEvent({ event, data: parsed })
}

async function readStream(
  response: Response,
  onEvent: (event: ChatStreamEvent) => void,
): Promise<void> {
  if (!response.body) {
    throw new Error('El backend no devolvió el flujo de la conversación.')
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { value, done } = await reader.read()
    buffer = (buffer + decoder.decode(value, { stream: !done })).replace(/\r\n/g, '\n')

    let frameEnd = buffer.indexOf('\n\n')
    while (frameEnd !== -1) {
      emitEvent(buffer.slice(0, frameEnd), onEvent)
      buffer = buffer.slice(frameEnd + 2)
      frameEnd = buffer.indexOf('\n\n')
    }

    if (done) break
  }

  if (buffer.trim()) emitEvent(buffer, onEvent)
}

export async function listChats(): Promise<ChatSummary[]> {
  return apiJson<ChatSummary[]>('/chats')
}

export async function createChat(
  title: string,
  workspaceId?: string | null,
): Promise<ChatSummary> {
  return apiJson<ChatSummary>('/chats', {
    method: 'POST',
    body: JSON.stringify({
      title,
      ...(workspaceId ? { workspace_id: workspaceId } : {}),
    }),
  })
}

export async function updateChatWorkspace(
  chatId: string,
  workspaceId: string | null,
): Promise<ChatSummary> {
  return apiJson<ChatSummary>(`/chats/${encodeURIComponent(chatId)}`, {
    method: 'PATCH',
    body: JSON.stringify({ workspace_id: workspaceId }),
  })
}

export async function deleteChat(chatId: string): Promise<void> {
  await apiRequest(`/chats/${encodeURIComponent(chatId)}`, { method: 'DELETE' })
}

export async function listMessages(chatId: string): Promise<ChatMessage[]> {
  return apiJson<ChatMessage[]>(`/chats/${encodeURIComponent(chatId)}/messages`)
}

export async function listAgentRuns(chatId: string): Promise<AgentRun[]> {
  return apiJson<AgentRun[]>(`/chats/${encodeURIComponent(chatId)}/agent-runs`)
}

export async function getAgentRun(chatId: string, runId: string): Promise<AgentRun> {
  return apiJson<AgentRun>(
    `/chats/${encodeURIComponent(chatId)}/agent-runs/${encodeURIComponent(runId)}`,
  )
}

export async function streamChat(
  chatId: string,
  payload: ChatStreamPayload,
  onEvent: (event: ChatStreamEvent) => void,
  signal: AbortSignal,
): Promise<void> {
  const response = await apiRequest(
    `/chats/${encodeURIComponent(chatId)}/messages/stream`,
    {
      method: 'POST',
      body: JSON.stringify(payload),
      signal,
    },
  )
  await readStream(response, onEvent)
}

export async function regenerateChatMessage(
  chatId: string,
  messageId: string,
  payload: Omit<ChatStreamPayload, 'content'>,
  onEvent: (event: ChatStreamEvent) => void,
  signal: AbortSignal,
): Promise<void> {
  const response = await apiRequest(
    `/chats/${encodeURIComponent(chatId)}/messages/${encodeURIComponent(messageId)}/regenerate`,
    {
      method: 'POST',
      body: JSON.stringify(payload),
      signal,
    },
  )
  await readStream(response, onEvent)
}
