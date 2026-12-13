import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { listAgentRuns, type AgentRun } from '../../api/chat'
import { listMcpServers } from '../../api/mcp'
import {
  listWorkspaceChanges,
  type Workspace,
  type WorkspaceChange,
} from '../../api/workspaces'
import ContextPanel from './ContextPanel'

vi.mock('../../api/chat', () => ({ listAgentRuns: vi.fn() }))
vi.mock('../../api/mcp', () => ({ listMcpServers: vi.fn() }))
vi.mock('../../api/workspaces', () => ({
  keepWorkspaceChanges: vi.fn(),
  listWorkspaceChanges: vi.fn(),
  revertWorkspaceChange: vi.fn(),
  revealWorkspace: vi.fn(),
}))

const WORKSPACE: Workspace = {
  id: 'ws-1',
  name: 'SzClient',
  description: null,
  path: 'C:/proyectos/SzClient',
  available: true,
  created_at: '',
  updated_at: '',
  last_opened_at: null,
}

const CHANGE: WorkspaceChange = {
  id: 1,
  workspace_id: 'ws-1',
  chat_id: 'chat-1',
  path: 'src/App.tsx',
  action: 'edit',
  diff: '@@ -1 +1 @@\n-viejo\n+nuevo',
  created_at: '',
}

const RUN: AgentRun = {
  id: 'run-1',
  agent_id: 'agent-1',
  agent_name: 'Analista',
  chat_id: 'chat-1',
  parent_run_id: 'root-1',
  status: 'completed',
  task: 'Revisar el módulo',
  result: null,
  error: null,
  thinking: null,
  started_at: '',
  finished_at: '',
  duration_ms: 1200,
}

function baseProps() {
  return {
    chatId: null as string | null,
    workspace: null as Workspace | null,
    refreshToken: 0,
    onOpenSettings: vi.fn(),
    notifyContextRefresh: vi.fn(),
    liveTools: {},
  }
}

describe('ContextPanel', () => {
  beforeEach(() => {
    vi.mocked(listMcpServers).mockResolvedValue([])
    vi.mocked(listWorkspaceChanges).mockResolvedValue([])
    vi.mocked(listAgentRuns).mockResolvedValue([])
  })

  it('renderiza las cuatro secciones con sus estados vacíos', async () => {
    const user = userEvent.setup()
    render(<ContextPanel {...baseProps()} />)

    expect(screen.getByRole('button', { name: 'Proyecto' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Archivos cambiados' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'MCP' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Subagentes/ })).toBeInTheDocument()

    expect(
      screen.getByText('Esta conversación aún no tiene un proyecto asignado.'),
    ).toBeInTheDocument()
    expect(screen.getByText('Sin cambios registrados.')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'MCP' }))
    expect(await screen.findByText('No hay servidores MCP configurados.')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /Subagentes/ }))
    expect(screen.getByText('Sin subagentes en esta conversación.')).toBeInTheDocument()
  })

  it('pliega y despliega una sección', async () => {
    const user = userEvent.setup()
    render(<ContextPanel {...baseProps()} />)

    const toggle = screen.getByRole('button', { name: 'Proyecto' })
    expect(toggle).toHaveAttribute('aria-expanded', 'true')

    await user.click(toggle)
    expect(toggle).toHaveAttribute('aria-expanded', 'false')
    expect(
      screen.queryByText('Esta conversación aún no tiene un proyecto asignado.'),
    ).not.toBeInTheDocument()

    await user.click(toggle)
    expect(toggle).toHaveAttribute('aria-expanded', 'true')
    expect(
      screen.getByText('Esta conversación aún no tiene un proyecto asignado.'),
    ).toBeInTheDocument()
  })

  it('muestra el proyecto, los cambios, los servidores y los subagentes cargados', async () => {
    const user = userEvent.setup()
    vi.mocked(listWorkspaceChanges).mockResolvedValue([CHANGE])
    vi.mocked(listMcpServers).mockResolvedValue([
      {
        name: 'playwright',
        server: { type: 'local', command: ['npx', 'playwright'] },
        status: 'connected',
        error: null,
        tools: [],
      },
    ])
    vi.mocked(listAgentRuns).mockResolvedValue([RUN])

    render(<ContextPanel {...baseProps()} chatId="chat-1" workspace={WORKSPACE} />)

    expect(await screen.findByText('SzClient')).toBeInTheDocument()
    expect(await screen.findByText('src/App.tsx')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'MCP' }))
    expect(await screen.findByText('playwright')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /Subagentes/ }))
    expect(await screen.findByText('Analista')).toBeInTheDocument()
    expect(screen.getByText('Completado')).toBeInTheDocument()
  })
})
