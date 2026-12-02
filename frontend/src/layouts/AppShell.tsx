import { useEffect, useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'

const SIDEBAR_STORAGE_KEY = 'szclient.sidebar.collapsed'

const navigationItems = [
  { to: '/chat', label: 'Chat', icon: 'chat' },
  { to: '/workspaces', label: 'Espacios de trabajo', icon: 'workspace' },
  { to: '/agents', label: 'Agentes', icon: 'agents' },
  { to: '/models', label: 'Modelos', icon: 'models' },
] as const

const pageTitles: Record<(typeof navigationItems)[number]['to'], string> = {
  '/chat': 'Chat',
  '/workspaces': 'Espacios de trabajo',
  '/agents': 'Agentes',
  '/models': 'Modelos',
}

function NavigationIcon({ name }: { name: (typeof navigationItems)[number]['icon'] | 'plus' | 'settings' }) {
  const paths = {
    chat: (
      <>
        <path d="M20 11.5a7.5 7.5 0 0 1-7.5 7.5H5l1.8-3.6A7.5 7.5 0 1 1 20 11.5Z" />
        <path d="M8.5 11.5h.01M12.5 11.5h.01M16.5 11.5h.01" />
      </>
    ),
    workspace: (
      <>
        <rect x="3" y="6" width="18" height="14" rx="2" />
        <path d="M8 6V4h8v2M3 11h18M10 11v2h4v-2" />
      </>
    ),
    agents: (
      <>
        <circle cx="9" cy="8" r="3" />
        <path d="M3 20v-1a6 6 0 0 1 12 0v1M16 5.2a3 3 0 0 1 0 5.6M17 14a5 5 0 0 1 4 5v1" />
      </>
    ),
    models: (
      <>
        <rect x="4" y="4" width="16" height="16" rx="2" />
        <path d="M9 9h6v6H9zM9 1v3M15 1v3M9 20v3M15 20v3M1 9h3M1 15h3M20 9h3M20 15h3" />
      </>
    ),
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
  const location = useLocation()
  const [sidebarCollapsed, setSidebarCollapsed] = useState(
    () => window.localStorage.getItem(SIDEBAR_STORAGE_KEY) === 'true',
  )
  const [contextOpen, setContextOpen] = useState(true)

  useEffect(() => {
    window.localStorage.setItem(SIDEBAR_STORAGE_KEY, String(sidebarCollapsed))
  }, [sidebarCollapsed])

  const route = location.pathname as keyof typeof pageTitles
  const showContext = route === '/chat' || route === '/workspaces'

  return (
    <div
      className="grid h-screen min-h-[700px] min-w-[1024px] overflow-hidden bg-bg"
      id="app-shell"
      style={{
        gridTemplateColumns: `${sidebarCollapsed ? '68px' : '264px'} minmax(0, 1fr) ${showContext && contextOpen ? '264px' : '0px'}`,
      }}
    >
      <aside className="flex min-h-0 flex-col overflow-hidden border-r border-line bg-surface">
        <div className="flex h-14 shrink-0 items-center justify-between border-b border-line px-3">
          <NavLink
            aria-label="SzAI, ir al chat"
            className="flex min-w-0 items-center gap-2 font-serif text-[19px] tracking-[-.02em] text-text"
            to="/chat"
          >
            <span className="text-accent">✦</span>
            {!sidebarCollapsed && <span>SzAI</span>}
          </NavLink>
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

        <div className="grid gap-3 p-3">
          <NavLink
            aria-label="Nuevo chat"
            className="flex h-10 items-center justify-center gap-2 rounded-[var(--radio)] border border-accent/30 bg-accent/10 px-2 text-sm font-semibold text-accent transition-colors hover:bg-accent/15 active:scale-[.98]"
            title={sidebarCollapsed ? 'Nuevo chat' : undefined}
            to="/chat"
          >
            <NavigationIcon name="plus" />
            {!sidebarCollapsed && <span>Nuevo chat</span>}
          </NavLink>

          <nav aria-label="Navegación principal" className="grid gap-1">
            {navigationItems.map((item) => (
              <NavLink
                aria-label={sidebarCollapsed ? item.label : undefined}
                className={({ isActive }) =>
                  `flex h-[38px] items-center gap-3 rounded-[var(--radio-s)] px-3 text-[13px] transition-colors hover:bg-surface-hover ${
                    isActive
                      ? 'bg-surface-raised text-text'
                      : 'text-muted'
                  } ${sidebarCollapsed ? 'justify-center px-0' : ''}`
                }
                key={item.to}
                title={sidebarCollapsed ? item.label : undefined}
                to={item.to}
              >
                <NavigationIcon name={item.icon} />
                {!sidebarCollapsed && <span>{item.label}</span>}
              </NavLink>
            ))}
          </nav>
        </div>

        <div className="mt-auto border-t border-line p-3">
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
        <header className="grid h-14 shrink-0 grid-cols-[1fr_auto_1fr] items-center border-b border-line px-[var(--pad-panel)]">
          <h1 className="truncate text-[13px] font-medium text-muted">
            {pageTitles[route] ?? 'SzAI'}
          </h1>
          <div
            aria-label="Espacio de trabajo seleccionado"
            className="workspace-chip flex max-w-[320px] items-center gap-2 truncate rounded-[var(--radio)] border border-line bg-surface px-3 py-2 text-xs text-muted"
            role="status"
          >
            <span className="truncate">Sin proyecto seleccionado</span>
          </div>
          <div className="flex justify-end">
            {showContext && (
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
            )}
          </div>
        </header>
        <div className="min-h-0 flex-1 overflow-auto">
          <Outlet />
        </div>
      </div>

      {showContext && contextOpen && (
        <aside aria-label="Panel de contexto" className="min-h-0 overflow-auto border-l border-line bg-surface px-[var(--pad-panel)] py-5">
          <h2 className="mb-5 text-[13px] font-semibold uppercase tracking-[.08em] text-text">Contexto</h2>
          <section aria-labelledby="context-project-title">
            <h3 className="text-[10px] font-bold uppercase tracking-[.12em] text-muted" id="context-project-title">
              Proyecto
            </h3>
            <p className="mt-3 text-xs leading-relaxed text-muted">
              Selecciona un workspace para ver su contexto.
            </p>
          </section>
        </aside>
      )}
    </div>
  )
}

export default AppShell
