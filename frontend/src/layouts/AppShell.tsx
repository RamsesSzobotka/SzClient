import { useCallback, useEffect, useState } from 'react'
import { Outlet, useLocation, useNavigate } from 'react-router-dom'

import { listChats, type ChatSummary } from '../api/chat'
import { useSession } from '../hooks/useSession'

const SIDEBAR_STORAGE_KEY = 'szclient.sidebar.collapsed'

function NavigationIcon({ name }: { name: 'plus' | 'settings' | 'logout' }) {
  const paths = {
    plus: <path d="M12 5v14M5 12h14" />,
    settings: (
      <>
        <path d="M12 8.5a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7Z" />
        <path d="m19.4 15 .1.1a1.7 1.7 0 0 1-2.4 2.4l-.1-.1a1.7 1.7 0 0 0-2.9 1.2v.2a1.7 1.7 0 0 1-3.4 0v-.2a1.7 1.7 0 0 0-2.9-1.2l-.1.1a1.7 1.7 0 0 1-2.4-2.4l.1-.1a1.7 1.7 0 0 0-1.2-2.9H4a1.7 1.7 0 0 1 0-3.4h.2a1.7 1.7 0 0 0 1.2-2.9l-.1-.1a1.7 1.7 0 0 1 2.4-2.4l.1.1a1.7 1.7 0 0 0 2.9-1.2V2a1.7 1.7 0 0 1 3.4 0v.2a1.7 1.7 0 0 0 2.9 1.2l.1-.1a1.7 1.7 0 0 1 2.4 2.4l-.1.1a1.7 1.7 0 0 0 1.2 2.9h.2a1.7 1.7 0 0 1 0 3.4h-.2a1.7 1.7 0 0 0-1.2 2.9Z" />
      </>
    ),
    logout: (
      <>
        <path d="M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3" />
        <path d="m10 17-5-5 5-5M5 12h11" />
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
  const location = useLocation()
  const { user, logout } = useSession()
  const [sidebarCollapsed, setSidebarCollapsed] = useState(
    () => window.localStorage.getItem(SIDEBAR_STORAGE_KEY) === 'true',
  )
  const [projectPickerOpen, setProjectPickerOpen] = useState(false)
  const [contextOpen, setContextOpen] = useState(true)
  const [chats, setChats] = useState<ChatSummary[]>([])
  const [historyLoading, setHistoryLoading] = useState(true)
  const [historyError, setHistoryError] = useState<string | null>(null)

  useEffect(() => {
    window.localStorage.setItem(SIDEBAR_STORAGE_KEY, String(sidebarCollapsed))
  }, [sidebarCollapsed])

  const refreshChats = useCallback(async () => {
    try {
      setChats(await listChats())
      setHistoryError(null)
    } catch (error) {
      setHistoryError(
        error instanceof Error ? error.message : 'No se pudo cargar el historial.',
      )
    } finally {
      setHistoryLoading(false)
    }
  }, [])

  useEffect(() => {
    let active = true
    void listChats()
      .then((loadedChats) => {
        if (!active) return
        setChats(loadedChats)
        setHistoryError(null)
      })
      .catch((error: unknown) => {
        if (active) {
          setHistoryError(
            error instanceof Error ? error.message : 'No se pudo cargar el historial.',
          )
        }
      })
      .finally(() => {
        if (active) setHistoryLoading(false)
      })

    return () => {
      active = false
    }
  }, [])

  function startNewChat() {
    setProjectPickerOpen(false)
    navigate('/chat')
  }

  return (
    <div
      className="grid h-full min-h-0 min-w-[1024px] overflow-auto bg-bg"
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
              {historyLoading ? (
                <p className="px-2 py-1 text-xs text-muted" role="status">Cargando conversaciones…</p>
              ) : historyError ? (
                <div className="grid gap-2 px-2 py-1">
                  <p className="text-xs leading-relaxed text-danger">{historyError}</p>
                  <button
                    className="w-fit text-xs text-accent hover:text-text"
                    onClick={() => {
                      setHistoryLoading(true)
                      void refreshChats()
                    }}
                    type="button"
                  >
                    Reintentar
                  </button>
                </div>
              ) : chats.length === 0 ? (
                <p className="px-2 py-1 text-xs leading-relaxed text-muted">
                  Sin conversaciones todavía.
                  <br />
                  Inicia un chat nuevo para empezar.
                </p>
              ) : (
                chats.map((chat) => {
                  const active = location.pathname === `/chat/${chat.id}`
                  return (
                    <button
                      aria-current={active ? 'page' : undefined}
                      className={`flex h-[38px] w-full min-w-0 items-center gap-2 rounded-[var(--radio-s)] px-2 text-left text-[13px] transition-colors ${
                        active
                          ? 'bg-surface-raised text-text'
                          : 'text-muted hover:bg-surface-hover hover:text-text'
                      }`}
                      key={chat.id}
                      onClick={() => navigate(`/chat/${chat.id}`)}
                      title={chat.title}
                      type="button"
                    >
                      <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${active ? 'bg-accent' : 'bg-muted/50'}`} />
                      <span className="truncate">{chat.title}</span>
                    </button>
                  )
                })
              )}
            </nav>
          </div>
        )}

        <div className="mt-auto shrink-0 border-t border-line p-3">
          {!sidebarCollapsed && user && (
            <p className="mb-1 truncate px-3 text-[11px] text-muted" title={user.username}>
              {user.username}
            </p>
          )}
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
          <button
            aria-label="Cerrar sesión"
            className={`flex h-[38px] w-full items-center gap-3 rounded-[var(--radio-s)] px-3 text-[13px] text-muted transition-colors hover:bg-surface-hover hover:text-text ${
              sidebarCollapsed ? 'justify-center px-0' : ''
            }`}
            onClick={() => void logout()}
            title={sidebarCollapsed ? 'Cerrar sesión' : undefined}
            type="button"
          >
            <NavigationIcon name="logout" />
            {!sidebarCollapsed && <span>Cerrar sesión</span>}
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
        <div className="flex min-h-0 flex-1 flex-col overflow-hidden">
          <Outlet context={{ refreshChats }} />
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
