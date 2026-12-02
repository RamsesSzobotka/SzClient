import { useEffect, useState } from 'react'
import { Outlet, useNavigate } from 'react-router-dom'

const SIDEBAR_STORAGE_KEY = 'szclient.sidebar.collapsed'

const chatSessions = [
  { id: 'conversation-1', title: 'Conversación 1' },
  { id: 'conversation-2', title: 'Conversación 2' },
  { id: 'conversation-3', title: 'Conversación 3' },
  { id: 'conversation-4', title: 'Conversación 4' },
  { id: 'conversation-5', title: 'Conversación 5' },
  { id: 'conversation-6', title: 'Conversación 6' },
  { id: 'conversation-7', title: 'Conversación 7' },
  { id: 'conversation-8', title: 'Conversación 8' },
  { id: 'conversation-9', title: 'Conversación 9' },
  { id: 'conversation-10', title: 'Conversación 10' },
  { id: 'conversation-11', title: 'Conversación 11' },
  { id: 'conversation-12', title: 'Conversación 12' },
] as const

function NavigationIcon({ name }: { name: 'plus' | 'settings' }) {
  const paths = {
    plus: <path d="M12 5v14M5 12h14" />,
    settings: (
      <>
        <path d="M12 8.5a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7Z" />
        <path d="m19.4 15 .1.1a1.7 1.7 0 0 1-2.4 2.4l-.1-.1a1.7 1.7 0 0 0-2.9 1.2v.2a1.7 1.7 0 0 1-3.4 0v-.2a1.7 1.7 0 0 0-2.9-1.2l-.1.1a1.7 1.7 0 0 1-2.4-2.4l.1-.1a1.7 1.7 0 0 0-1.2-2.9H4a1.7 1.7 0 0 1 0-3.4h.2a1.7 1.7 0 0 0 1.2-2.9l-.1-.1a1.7 1.7 0 0 1 2.4-2.4l.1.1a1.7 1.7 0 0 0 2.9-1.2V2a1.7 1.7 0 0 1 3.4 0v.2a1.7 1.7 0 0 0 2.9 1.2l.1-.1a1.7 1.7 0 0 1 2.4 2.4l-.1.1a1.7 1.7 0 0 0 1.2 2.9h.2a1.7 1.7 0 0 1 0 3.4h-.2a1.7 1.7 0 0 0-1.2 2.9Z" />
      </>
    ),
  }

  return (
    <svg
      aria-hidden="true"
      className="h-[18px] w-[18px] shrink-0"
      fill="none"
      stroke="currentColor"
      strokeLinecap="round"
      strokeLinejoin="round"
      strokeWidth="1.8"
      viewBox="0 0 24 24"
    >
      {paths[name]}
    </svg>
  )
}

function AppShell({ onOpenSettings }: { onOpenSettings: () => void }) {
  const navigate = useNavigate()
  const [sidebarCollapsed, setSidebarCollapsed] = useState(
    () => window.localStorage.getItem(SIDEBAR_STORAGE_KEY) === 'true',
  )
  const [activeChatId, setActiveChatId] = useState<string | null>(null)
  const [projectPickerOpen, setProjectPickerOpen] = useState(false)
  const [contextOpen, setContextOpen] = useState(true)

  useEffect(() => {
    window.localStorage.setItem(SIDEBAR_STORAGE_KEY, String(sidebarCollapsed))
  }, [sidebarCollapsed])

  function startNewChat() {
    setActiveChatId(null)
    setProjectPickerOpen(false)
    navigate('/chat')
  }

  function openChat(chatId: string) {
    setActiveChatId(chatId)
    setProjectPickerOpen(false)
    navigate('/chat')
  }

  return (
    <div
      className="grid h-screen min-h-[700px] min-w-[1024px] overflow-hidden bg-bg"
      id="app-shell"
      style={{
        gridTemplateColumns: `${sidebarCollapsed ? '68px' : '264px'} minmax(0, 1fr) ${contextOpen ? '264px' : '0px'}`,
      }}
    >
      <aside className="flex min-h-0 flex-col overflow-hidden border-r border-line bg-surface">
        <div className="flex h-14 shrink-0 items-center justify-between border-b border-line px-3">
          <div
            aria-label="SzAI"
            role="img"
            className="flex min-w-0 items-center gap-2 font-serif text-[19px] tracking-[-.02em] text-text"
          >
            <span className="text-accent">✦</span>
            {!sidebarCollapsed && <span>SzAI</span>}
          </div>
          <button
            aria-label={sidebarCollapsed ? 'Expandir menú' : 'Contraer menú'}
            className="grid h-7 w-7 shrink-0 place-items-center rounded-[var(--radio-s)] text-muted transition-colors hover:bg-surface-hover hover:text-text"
            onClick={() => setSidebarCollapsed((collapsed) => !collapsed)}
            title={sidebarCollapsed ? 'Expandir menú' : 'Contraer menú'}
            type="button"
          >
            <svg aria-hidden="true" className="h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path d={sidebarCollapsed ? 'M9 5l7 7-7 7' : 'M15 5l-7 7 7 7'} strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" />
            </svg>
          </button>
        </div>

        <div className="shrink-0 p-3">
          <button
            aria-label="Nuevo chat"
            className="flex h-10 w-full items-center justify-center gap-2 rounded-[var(--radio)] border border-accent/30 bg-accent/10 px-2 text-sm font-semibold text-accent transition-colors hover:bg-accent/15 active:scale-[.98]"
            onClick={startNewChat}
            title={sidebarCollapsed ? 'Nuevo chat' : undefined}
            type="button"
          >
            <NavigationIcon name="plus" />
            {!sidebarCollapsed && <span>Nuevo chat</span>}
          </button>
        </div>

        {!sidebarCollapsed && (
          <div className="sidebar-history min-h-0 flex-1 overflow-y-auto px-3 pb-3">
            <h2 className="mb-2 px-2 text-[10px] font-bold uppercase tracking-[.12em] text-muted">
              Historial de chats
            </h2>
            <nav aria-label="Historial de chats" className="grid gap-1">
              {chatSessions.map((chat) => (
                <button
                  aria-pressed={activeChatId === chat.id}
                  className={`flex h-[38px] min-w-0 items-center gap-2 rounded-[var(--radio-s)] px-2 text-left text-[13px] transition-colors hover:bg-surface-hover ${
                    activeChatId === chat.id
                      ? 'bg-surface-raised text-text'
                      : 'text-muted'
                  }`}
                  key={chat.id}
                  onClick={() => openChat(chat.id)}
                  type="button"
                >
                  <span
                    aria-hidden="true"
                    className={`h-1.5 w-1.5 shrink-0 rounded-full ${
                      activeChatId === chat.id ? 'bg-accent' : 'bg-muted'
                    }`}
                  />
                  <span className="truncate">{chat.title}</span>
                </button>
              ))}
            </nav>
          </div>
        )}

        <div className="mt-auto shrink-0 border-t border-line p-3">
          <button
            aria-label="Configuración"
            className={`flex h-[38px] w-full items-center gap-3 rounded-[var(--radio-s)] px-3 text-[13px] text-muted transition-colors hover:bg-surface-hover hover:text-text ${
              sidebarCollapsed ? 'justify-center px-0' : ''
            }`}
            onClick={onOpenSettings}
            title={sidebarCollapsed ? 'Configuración' : undefined}
            type="button"
          >
            <NavigationIcon name="settings" />
            {!sidebarCollapsed && <span>Configuración</span>}
          </button>
        </div>
      </aside>

      <div className="flex min-h-0 min-w-0 flex-col">
        <header className="relative grid h-14 shrink-0 grid-cols-[1fr_auto_1fr] items-center border-b border-line px-[var(--pad-panel)]">
          <h1 className="truncate text-[13px] font-medium text-muted">Chat</h1>
          <div className="project-selector flex max-w-[320px] items-center">
            <button
              aria-expanded={projectPickerOpen}
              aria-controls="project-picker"
              aria-label="Proyecto de esta conversación: sin proyecto"
              className="h-9 min-w-0 truncate rounded-l-[var(--radio-s)] border border-line bg-surface px-3 text-xs text-muted transition-colors hover:bg-surface-hover"
              onClick={() => setProjectPickerOpen((open) => !open)}
              type="button"
            >
              Sin proyecto
            </button>
            <button
              aria-expanded={projectPickerOpen}
              aria-controls="project-picker"
              aria-label={projectPickerOpen ? 'Cerrar selector de proyecto' : 'Seleccionar proyecto'}
              className="grid h-9 w-9 shrink-0 place-items-center rounded-r-[var(--radio-s)] border border-l-0 border-line bg-surface text-muted transition-colors hover:bg-surface-hover"
              onClick={() => setProjectPickerOpen((open) => !open)}
              type="button"
            >
              <svg aria-hidden="true" className="h-3.5 w-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path d="m7 10 5 5 5-5" strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" />
              </svg>
            </button>
          </div>
          <div className="flex justify-end">
            <button
              aria-expanded={contextOpen}
              aria-label={contextOpen ? 'Ocultar contexto' : 'Mostrar contexto'}
              className={`flex h-9 items-center gap-2 rounded-[var(--radio-s)] border px-3 text-xs transition-colors ${
                contextOpen
                  ? 'border-accent bg-accent text-send-text hover:bg-send-hover'
                  : 'border-line bg-surface-raised text-muted hover:bg-surface-hover'
              }`}
              onClick={() => setContextOpen((open) => !open)}
              title={contextOpen ? 'Ocultar contexto' : 'Mostrar contexto'}
              type="button"
            >
              <svg aria-hidden="true" className="h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <rect height="16" rx="2" strokeWidth="1.8" width="18" x="3" y="4" />
                <path d={contextOpen ? 'M15 4v16' : 'M9 4v16'} strokeLinecap="round" strokeWidth="1.8" />
              </svg>
              <span className="context-label">Contexto</span>
            </button>
          </div>
          <div
            aria-label="Selector de proyecto"
            className="absolute left-1/2 top-[52px] z-10 w-[280px] -translate-x-1/2 rounded-[var(--radio)] border border-line bg-surface-raised p-4 shadow-xl"
            hidden={!projectPickerOpen}
            id="project-picker"
            role="status"
          >
            <p className="text-sm font-medium text-text">Asocia un proyecto a esta conversación</p>
            <p className="mt-2 text-xs leading-relaxed text-muted">
              El selector de proyectos estará disponible en una próxima actualización.
            </p>
          </div>
        </header>
        <div className="min-h-0 flex-1 overflow-auto">
          <Outlet />
        </div>
      </div>

      {contextOpen && (
        <aside aria-label="Panel de contexto" className="min-h-0 overflow-auto border-l border-line bg-surface px-[var(--pad-panel)] py-5">
          <h2 className="mb-5 text-[13px] font-semibold uppercase tracking-[.08em] text-text">Contexto</h2>
          <section aria-labelledby="context-project-title">
            <h3 className="text-[10px] font-bold uppercase tracking-[.12em] text-muted" id="context-project-title">
              Proyecto
            </h3>
            <p className="mt-3 text-xs leading-relaxed text-muted">
              Esta conversación aún no tiene un proyecto asignado.
            </p>
          </section>
        </aside>
      )}
    </div>
  )
}

export default AppShell
