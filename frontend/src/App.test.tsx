import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { listMcpServers } from './api/mcp'
import { SettingsModal } from './App'

vi.mock('./api/mcp', () => ({
  createMcpServer: vi.fn(),
  deleteMcpServer: vi.fn(),
  listMcpServers: vi.fn(),
  testMcpServer: vi.fn(),
  updateMcpServer: vi.fn(),
}))

const SECTION_LABELS = ['General', 'Workspaces', 'Agentes', 'Modelos y proveedores', 'MCP']

function renderSettings() {
  return render(<SettingsModal onClose={vi.fn()} onOpenWorkspace={vi.fn()} />)
}

describe('SettingsModal', () => {
  beforeEach(() => {
    vi.mocked(listMcpServers).mockResolvedValue([])
  })

  it('renderiza una entrada de navegación por cada sección', () => {
    renderSettings()

    const nav = screen.getByRole('navigation', { name: 'Secciones de configuración' })
    const buttons = within(nav).getAllByRole('button')

    expect(buttons.map((button) => button.textContent)).toEqual(SECTION_LABELS)
    expect(within(nav).getByRole('button', { name: 'General' })).toHaveAttribute(
      'aria-pressed',
      'true',
    )
  })

  it('cambia el contenido al navegar a otra sección', async () => {
    const user = userEvent.setup()
    renderSettings()

    const nav = screen.getByRole('navigation', { name: 'Secciones de configuración' })
    const mcpButton = within(nav).getByRole('button', { name: 'MCP' })
    expect(mcpButton).toHaveAttribute('aria-pressed', 'false')
    expect(screen.getByText('Tema oscuro e idioma español.')).toBeInTheDocument()

    await user.click(mcpButton)

    expect(mcpButton).toHaveAttribute('aria-pressed', 'true')
    expect(
      await screen.findByRole('heading', { name: 'Servidores MCP' }),
    ).toBeInTheDocument()
    expect(screen.queryByText('Tema oscuro e idioma español.')).not.toBeInTheDocument()
  })
})
