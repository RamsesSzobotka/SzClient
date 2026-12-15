import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Outlet, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { listAgentPermissions, listAgents } from '../../api/agents'
import { decideAuthorization } from '../../api/approvals'
import { deleteAttachment, uploadAttachment } from '../../api/attachments'
import { listMessages, streamChat, type ChatMessage, type ChatStreamEvent } from '../../api/chat'
import { listModels, type ProviderModel } from '../../api/models'
import ChatPage from './ChatPage'

vi.mock('../../api/agents', () => ({
  getAgent: vi.fn(),
  listAgentPermissions: vi.fn(),
  listAgents: vi.fn(),
}))
vi.mock('../../api/chat', () => ({
  createChat: vi.fn(),
  listMessages: vi.fn(),
  regenerateChatMessage: vi.fn(),
  streamChat: vi.fn(),
}))
vi.mock('../../api/approvals', () => ({ decideAuthorization: vi.fn() }))
vi.mock('../../api/attachments', () => ({
  deleteAttachment: vi.fn(),
  uploadAttachment: vi.fn(),
}))
vi.mock('../../api/models', () => ({ listModels: vi.fn() }))

const MODEL: ProviderModel = {
  id: 'model-1',
  provider_id: 'provider-1',
  provider_type: 'local',
  model: 'llama3',
  provider_name: 'Local',
  context_length: 8192,
  num_ctx: 8192,
  capabilities: [],
}

const PLAN_AGENT = {
  id: 'agent-1',
  name: 'Plan',
  description: '',
  specialty: null,
  agent_type: 'main' as const,
  allowed_tools: [],
  use_mcp: false,
  enabled: true,
  created_at: '',
  updated_at: '',
}

function deferred() {
  let resolve!: () => void
  const promise = new Promise<void>((res) => {
    resolve = res
  })
  return { promise, resolve }
}

function assistantMessage(patch: Partial<ChatMessage>): ChatMessage {
  return {
    id: 'message-1',
    chat_id: 'chat-1',
    role: 'assistant',
    content: '',
    status: 'completed',
    thinking: null,
    model: 'llama3',
    metadata_json: {},
    created_at: '2026-12-13T00:00:00Z',
    ...patch,
  }
}

function mockStream(
  emit?: (onEvent: (event: ChatStreamEvent) => void) => void,
  pending = deferred(),
) {
  vi.mocked(streamChat).mockImplementation((_chatId, _payload, onEvent) => {
    emit?.(onEvent)
    return pending.promise
  })
  return pending
}

function renderChat(chatId = 'chat-1') {
  const outlet = {
    refreshChats: vi.fn().mockResolvedValue(undefined),
    workspaceId: null as string | null,
    notifyContextRefresh: vi.fn(),
    liveTools: {},
    recordLiveTool: vi.fn(),
  }
  return render(
    <MemoryRouter>
      <Routes>
        <Route element={<Outlet context={outlet} />}>
          <Route path="/" element={<ChatPage chatId={chatId} />} />
        </Route>
      </Routes>
    </MemoryRouter>,
  )
}

async function waitForComposerReady() {
  await screen.findByText('¿En qué puedo ayudarte?')
  await waitFor(() =>
    expect(screen.getByRole('button', { name: 'Enviar mensaje' })).toBeDisabled(),
  )
}

describe('ChatPage · composer', () => {
  beforeEach(() => {
    vi.mocked(listModels).mockResolvedValue([MODEL])
    vi.mocked(listAgents).mockResolvedValue([PLAN_AGENT])
    vi.mocked(listAgentPermissions).mockResolvedValue({ agents: [], tools: [] })
    vi.mocked(listMessages).mockResolvedValue([])
    vi.mocked(streamChat).mockResolvedValue(undefined)
    vi.mocked(decideAuthorization).mockResolvedValue(undefined)
  })

  it('muestra la carga y luego el estado vacío con el envío deshabilitado', async () => {
    renderChat()

    expect(screen.getByText('Cargando conversación…')).toBeInTheDocument()
    expect(await screen.findByText('¿En qué puedo ayudarte?')).toBeInTheDocument()
    expect(screen.getByLabelText('Escribe tu mensaje')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Enviar mensaje' })).toBeDisabled()
  })

  it('habilita el envío al escribir, llama a la API una vez y se detiene durante el streaming', async () => {
    const user = userEvent.setup()
    const pending = mockStream()
    renderChat()
    await waitForComposerReady()

    await user.type(screen.getByLabelText('Escribe tu mensaje'), 'Hola')
    const send = screen.getByRole('button', { name: 'Enviar mensaje' })
    await waitFor(() => expect(send).toBeEnabled())

    await user.click(send)

    expect(streamChat).toHaveBeenCalledTimes(1)
    const [chatId, payload] = vi.mocked(streamChat).mock.calls[0]
    expect(chatId).toBe('chat-1')
    expect(payload.content).toBe('Hola')
    expect(screen.getByText('Hola')).toBeInTheDocument()

    // Mientras transmite el botón de envío se sustituye por el de detener.
    expect(screen.getByRole('button', { name: 'Detener respuesta' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Enviar mensaje' })).not.toBeInTheDocument()

    pending.resolve()
  })

  it('muestra en un aviso el error al cargar los modelos', async () => {
    vi.mocked(listModels).mockRejectedValue(new Error('sin modelos'))

    renderChat()

    expect(await screen.findByRole('alert')).toHaveTextContent('sin modelos')
  })
})

describe('ChatPage · tarjeta de aprobación', () => {
  beforeEach(() => {
    vi.mocked(listModels).mockResolvedValue([MODEL])
    vi.mocked(listAgents).mockResolvedValue([PLAN_AGENT])
    vi.mocked(listAgentPermissions).mockResolvedValue({ agents: [], tools: [] })
    vi.mocked(listMessages).mockResolvedValue([])
    vi.mocked(decideAuthorization).mockResolvedValue(undefined)
  })

  async function requestApproval() {
    const user = userEvent.setup()
    const pending = mockStream((onEvent) =>
      onEvent({
        event: 'aprobacion',
        data: {
          authorization_id: 'auth-1',
          kind: 'command',
          command: 'rm -rf build',
          cwd: '/tmp/ws',
        },
      }),
    )
    renderChat()
    await waitForComposerReady()
    await user.type(screen.getByLabelText('Escribe tu mensaje'), 'Borra build')
    await user.click(screen.getByRole('button', { name: 'Enviar mensaje' }))
    expect(await screen.findByText('¿Autorizar este comando?')).toBeInTheDocument()
    return { user, pending }
  }

  it('al aprobar llama a la API y retira la tarjeta', async () => {
    const { user, pending } = await requestApproval()

    await user.click(screen.getByRole('button', { name: 'Aprobar' }))

    await waitFor(() =>
      expect(decideAuthorization).toHaveBeenCalledWith('auth-1', 'command', true, undefined),
    )
    await waitFor(() =>
      expect(screen.queryByText('¿Autorizar este comando?')).not.toBeInTheDocument(),
    )
    pending.resolve()
  })

  it('al denegar llama a la API y retira la tarjeta', async () => {
    const { user, pending } = await requestApproval()

    await user.click(screen.getByRole('button', { name: 'Denegar' }))

    await waitFor(() =>
      expect(decideAuthorization).toHaveBeenCalledWith('auth-1', 'command', false, undefined),
    )
    await waitFor(() =>
      expect(screen.queryByText('¿Autorizar este comando?')).not.toBeInTheDocument(),
    )
    pending.resolve()
  })
})

describe('ChatPage · adjuntos', () => {
  beforeEach(() => {
    vi.mocked(listModels).mockResolvedValue([MODEL])
    vi.mocked(listAgents).mockResolvedValue([PLAN_AGENT])
    vi.mocked(listAgentPermissions).mockResolvedValue({ agents: [], tools: [] })
    vi.mocked(listMessages).mockResolvedValue([])
    vi.mocked(decideAuthorization).mockResolvedValue(undefined)
    vi.mocked(deleteAttachment).mockResolvedValue(undefined)
    vi.mocked(uploadAttachment).mockResolvedValue({
      id: 'att-1',
      filename: 'nota.txt',
      mime_type: 'text/plain',
      size_bytes: 2048,
      created_at: '2026-12-14T00:00:00Z',
    })
  })

  function chooseFile(name = 'nota.txt') {
    const input = document.querySelector<HTMLInputElement>('input[type="file"]')
    if (!input) throw new Error('No se encontró el selector de archivos')
    fireEvent.change(input, {
      target: { files: [new File(['hola'], name, { type: 'text/plain' })] },
    })
  }

  it('sube el archivo, lo muestra como preview y lo quita con la x', async () => {
    const user = userEvent.setup()
    renderChat()
    await waitForComposerReady()

    chooseFile()

    const preview = await screen.findByLabelText('Archivos adjuntos del mensaje nuevo')
    expect(preview).toHaveTextContent('nota.txt')
    expect(preview).toHaveTextContent('2 kB')

    await user.click(screen.getByRole('button', { name: 'Quitar nota.txt' }))

    await waitFor(() =>
      expect(screen.queryByLabelText('Archivos adjuntos del mensaje nuevo')).not.toBeInTheDocument(),
    )
    expect(deleteAttachment).toHaveBeenCalledWith('att-1')
  })

  it('envía el adjunto sin texto y lo muestra bajo el mensaje', async () => {
    const user = userEvent.setup()
    const pending = mockStream()
    renderChat()
    await waitForComposerReady()

    chooseFile()
    await waitFor(() =>
      expect(screen.getByRole('button', { name: 'Enviar mensaje' })).toBeEnabled(),
    )

    await user.click(screen.getByRole('button', { name: 'Enviar mensaje' }))

    expect(streamChat).toHaveBeenCalledTimes(1)
    const [, payload] = vi.mocked(streamChat).mock.calls[0]
    expect(payload.attachment_ids).toEqual(['att-1'])

    const sent = await screen.findByLabelText('Archivos adjuntos del mensaje')
    expect(sent).toHaveTextContent('nota.txt')
    pending.resolve()
  })
})

describe('ChatPage · errores del asistente', () => {
  beforeEach(() => {
    vi.mocked(listModels).mockResolvedValue([MODEL])
    vi.mocked(listAgents).mockResolvedValue([PLAN_AGENT])
    vi.mocked(listAgentPermissions).mockResolvedValue({ agents: [], tools: [] })
  })

  it('muestra el texto guardado cuando la respuesta falla con adjuntos', async () => {
    vi.mocked(listMessages).mockResolvedValue([
      assistantMessage({
        status: 'error',
        content:
          'No se pudo completar la respuesta: el proveedor tardó demasiado. Si adjuntaste imágenes o documentos, prueba con otro modelo.',
      }),
    ])

    renderChat()

    expect(
      await screen.findByText(/Si adjuntaste imágenes o documentos/),
    ).toBeInTheDocument()
  })
})

describe('ChatPage · bloque Pensando', () => {
  beforeEach(() => {
    vi.mocked(listModels).mockResolvedValue([MODEL])
    vi.mocked(listAgents).mockResolvedValue([PLAN_AGENT])
    vi.mocked(listAgentPermissions).mockResolvedValue({ agents: [], tools: [] })
    vi.mocked(streamChat).mockResolvedValue(undefined)
    vi.mocked(decideAuthorization).mockResolvedValue(undefined)
  })

  it('se pliega y despliega el razonamiento del mensaje', async () => {
    vi.mocked(listMessages).mockResolvedValue([
      assistantMessage({ content: 'Respuesta final', thinking: 'Razonamiento interno' }),
    ])
    const user = userEvent.setup()

    renderChat()

    expect(await screen.findByText('Respuesta final')).toBeInTheDocument()
    const toggle = screen.getByRole('button', { name: 'Pensando' })
    expect(toggle).toHaveAttribute('aria-expanded', 'false')
    expect(screen.queryByText('Razonamiento interno')).not.toBeInTheDocument()

    await user.click(toggle)
    expect(toggle).toHaveAttribute('aria-expanded', 'true')
    expect(screen.getByText('Razonamiento interno')).toBeInTheDocument()

    await user.click(toggle)
    expect(toggle).toHaveAttribute('aria-expanded', 'false')
    expect(screen.queryByText('Razonamiento interno')).not.toBeInTheDocument()
  })

  it('mientras la respuesta está vacía muestra el indicador de carga', async () => {
    vi.mocked(listMessages).mockResolvedValue([
      assistantMessage({ status: 'streaming', content: '' }),
    ])

    renderChat()

    expect(
      await screen.findByRole('status', { name: 'El asistente está pensando' }),
    ).toBeInTheDocument()
  })
})
