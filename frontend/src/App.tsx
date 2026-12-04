import { useCallback, useEffect, useRef, useState } from 'react'
import { Navigate, Route, Routes, useNavigate, useParams } from 'react-router-dom'

import ChatPage from './features/chat/ChatPage'
import LoginPage from './features/auth/LoginPage'
import McpSettings from './features/mcp/McpSettings'
import ProviderSettings from './features/models/ProviderSettings'
import WorkspaceSettings from './features/workspaces/WorkspaceSettings'
import { useSession } from './hooks/useSession'
import AppShell from './layouts/AppShell'

function GeneralSection() {
  return (
    <section className="grid content-start gap-4">
      <h3 className="text-sm font-semibold">General</h3>
      <p className="text-sm text-muted">Tema oscuro e idioma español.</p>
    </section>
  )
}

function AgentsSection() {
  return (
    <section className="grid content-start gap-4">
      <div>
        <h3 className="text-sm font-semibold">Agentes</h3>
        <p className="mt-2 text-sm leading-relaxed text-muted">
          La creación y administración de agentes estará disponible aquí.
        </p>
      </div>
      <div className="rounded-[var(--radio)] border border-line bg-bg p-4 text-sm text-muted">
        Los agentes configurados aparecerán en esta sección.
      </div>
      <button
        className="w-fit rounded-[var(--radio-s)] bg-accent px-3 py-2 text-xs font-semibold text-send-text opacity-50"
        disabled
        type="button"
      >
        Crear agente
      </button>
    </section>
  )
}

function SettingsModal({
  onClose,
  onOpenWorkspace,
}: {
  onClose: () => void
  onOpenWorkspace: (workspaceId: string) => void
}) {
  const sections = [
    { id: 'general', label: 'General', content: <GeneralSection /> },
    {
      id: 'workspaces',
      label: 'Workspaces',
      content: <WorkspaceSettings onOpenWorkspace={onOpenWorkspace} />,
    },
    { id: 'agents', label: 'Agentes', content: <AgentsSection /> },
    { id: 'models', label: 'Modelos y proveedores', content: <ProviderSettings /> },
    { id: 'mcp', label: 'MCP', content: <McpSettings /> },
  ]
  const [activeSection, setActiveSection] = useState(sections[0].id)
  const dialogRef = useRef<HTMLDialogElement>(null)
  const closeButtonRef = useRef<HTMLButtonElement>(null)
  const activeContent =
    sections.find((section) => section.id === activeSection)?.content ?? sections[0].content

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
      aria-labelledby="settings-title"
      className="settings-dialog grid h-[560px] w-[760px] max-h-[calc(100vh-32px)] max-w-[calc(100vw-32px)] grid-rows-[auto_1fr] overflow-hidden rounded-[var(--radio-modal)] border border-line bg-surface shadow-2xl"
      ref={dialogRef}
    >
      <header className="flex items-center justify-between border-b border-line px-5 py-4">
        <div>
          <h2 className="font-serif text-2xl" id="settings-title">
            Configuración
          </h2>
          <p className="mt-1 text-xs text-muted">Ajustes de SzClient</p>
        </div>
        <button
          aria-label="Cerrar configuración"
          className="grid h-8 w-8 place-items-center rounded-[var(--radio-s)] text-muted hover:bg-surface-hover hover:text-text"
          onClick={onClose}
          ref={closeButtonRef}
          type="button"
        >
          <svg aria-hidden="true" className="h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path d="m6 6 12 12M18 6 6 18" strokeLinecap="round" strokeWidth="2" />
          </svg>
        </button>
      </header>
      <div className="grid min-h-0 grid-cols-[178px_1fr]">
        <nav
          aria-label="Secciones de configuración"
          className="flex min-h-0 flex-col gap-1 overflow-auto border-r border-line p-3"
        >
          {sections.map((section) => (
            <button
              aria-pressed={activeSection === section.id}
              className="min-h-8 rounded-[var(--radio-s)] px-3 py-2 text-left text-xs text-muted hover:bg-surface-hover aria-pressed:bg-accent/10 aria-pressed:text-accent"
              key={section.id}
              onClick={() => setActiveSection(section.id)}
              type="button"
            >
              {section.label}
            </button>
          ))}
        </nav>
        <div className="min-h-0 overflow-auto p-5">
          {activeContent}
        </div>
      </div>
    </dialog>
  )
}

function ChatRoute() {
  const { chatId } = useParams()
  return <ChatPage chatId={chatId} key={chatId ?? 'new'} />
}

function App() {
  const { user, loading } = useSession()
  const navigate = useNavigate()
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [newChatWorkspaceId, setNewChatWorkspaceId] = useState<string | null>(null)
  const closeSettings = useCallback(() => setSettingsOpen(false), [])
  const openWorkspace = useCallback(
    (workspaceId: string) => {
      setNewChatWorkspaceId(workspaceId)
      setSettingsOpen(false)
      navigate('/chat')
    },
    [navigate],
  )

  if (loading) {
    return (
      <main className="grid h-full place-items-center bg-bg" role="status">
        <p className="text-sm text-muted">Comprobando sesión…</p>
      </main>
    )
  }

  return (
    <>
      <Routes>
        <Route
          element={user ? <Navigate replace to="/chat" /> : <LoginPage />}
          path="/login"
        />
        <Route
          element={
            user ? (
              <AppShell
                newChatWorkspaceId={newChatWorkspaceId}
                onOpenSettings={() => setSettingsOpen(true)}
                setNewChatWorkspaceId={setNewChatWorkspaceId}
              />
            ) : (
              <Navigate replace to="/login" />
            )
          }
        >
          <Route index element={<Navigate replace to="/chat" />} />
          <Route element={<ChatRoute />} path="/chat/:chatId?" />
          <Route path="*" element={<Navigate replace to="/chat" />} />
        </Route>
      </Routes>
      {user && settingsOpen && (
        <SettingsModal onClose={closeSettings} onOpenWorkspace={openWorkspace} />
      )}
    </>
  )
}

export default App
