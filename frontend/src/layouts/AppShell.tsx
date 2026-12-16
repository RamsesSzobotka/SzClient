import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type Dispatch,
  type SetStateAction,
} from 'react'
import { Outlet, useLocation, useNavigate } from 'react-router-dom'

import { deleteChat, listChats, updateChatWorkspace, type ChatSummary } from '../api/chat'
import { listWorkspaces, type Workspace } from '../api/workspaces'
import ContextPanel from '../features/context/ContextPanel'
import DocumentsDialog from '../features/documents/DocumentsDialog'
import NewWorkspaceDialog from '../features/workspaces/NewWorkspaceDialog'
import {
  upsertLiveTool,
  type LiveToolActivity,
  type LiveToolActivityMap,
} from '../hooks/liveToolActivity'
import { useSession } from '../hooks/useSession'

const SIDEBAR_STORAGE_KEY = 'szclient.sidebar.collapsed'

function errorMessage(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback
}

function NavigationIcon({ name }: { name: 'plus' | 'settings' | 'logout' | 'trash' | 'check' | 'x' | 'documents' }) {
  const paths = {
    plus: <path d="M12 5v14M5 12h14" />,
    documents: (
      <>
        <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z" />
        <path d="M14 2v6h6" />
        <path d="M8 13h8M8 17h5" />
      </>
    ),
    trash: (
      <>
        <path d="M3 6h18" />
        <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6" />
        <path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
        <path d="M10 11v6M14 11v6" />
      </>
    ),
    check: <path d="M20 6 9 17l-5-5" />,
    x: <path d="m6 6 12 12M18 6 6 18" />,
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

interface AppShellProps {
  onOpenSettings: () => void
  newChatWorkspaceId: string | null
  setNewChatWorkspaceId: Dispatch<SetStateAction<string | null>>
}

function AppShell({ onOpenSettings, newChatWorkspaceId, setNewChatWorkspaceId }: AppShellProps) {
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
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null)
  const [deletingId, setDeletingId] = useState<string | null>(null)
  const [deleteError, setDeleteError] = useState<string | null>(null)
  const [workspaces, setWorkspaces] = useState<Workspace[]>([])
  const [workspacesLoading, setWorkspacesLoading] = useState(true)
  const [workspacesError, setWorkspacesError] = useState<string | null>(null)
  const [projectError, setProjectError] = useState<string | null>(null)
  const [projectSaving, setProjectSaving] = useState(false)
  const [newWorkspaceOpen, setNewWorkspaceOpen] = useState(false)
  const [documentsOpen, setDocumentsOpen] = useState(false)
  const [contextVersion, setContextVersion] = useState(0)
  const [liveTools, setLiveTools] = useState<LiveToolActivityMap>({})
  const contextRefreshTimerRef = useRef<number | null>(null)

  const chatId = location.pathname.startsWith('/chat/')
    ? location.pathname.slice('/chat/'.length).split('/')[0]
    : null
  const currentChat = chatId ? chats.find((chat) => chat.id === chatId) : undefined
  const currentWorkspaceId = currentChat ? currentChat.workspace_id : newChatWorkspaceId
  const currentWorkspace =
    workspaces.find((workspace) => workspace.id === currentWorkspaceId) ?? null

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

  async function removeChat(chatId: string) {
    setDeletingId(chatId)
    setDeleteError(null)
    try {
      await deleteChat(chatId)
      setConfirmDeleteId(null)
      if (location.pathname === `/chat/${chatId}`) navigate('/chat')
      await refreshChats()
    } catch (error) {
      setDeleteError(errorMessage(error, 'No se pudo eliminar el chat.'))
    } finally {
      setDeletingId(null)
    }
  }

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

  const refreshWorkspaces = useCallback(async () => {
    try {
      const loaded = await listWorkspaces()
      setWorkspaces(loaded)
      setNewChatWorkspaceId((current) =>
        current && !loaded.some((workspace) => workspace.id === current) ? null : current,
      )
      setWorkspacesError(null)
    } catch (error) {
      setWorkspacesError(errorMessage(error, 'No se pudieron cargar los workspaces.'))
    } finally {
      setWorkspacesLoading(false)
    }
  }, [setNewChatWorkspaceId])

  useEffect(() => {
    void (async () => {
      await refreshWorkspaces()
    })()
  }, [refreshWorkspaces])

  function toggleProjectPicker() {
    if (!projectPickerOpen) {
      setProjectError(null)
      void refreshWorkspaces()
      void refreshChats()
    }
    setProjectPickerOpen((open) => !open)
  }

  async function selectWorkspace(workspaceId: string | null) {
    setProjectPickerOpen(false)
    setProjectError(null)

    if (!chatId) {
      setNewChatWorkspaceId(workspaceId)
      return
    }

    setProjectSaving(true)
    try {
      const updated = await updateChatWorkspace(chatId, workspaceId)
      setChats((current) =>
        current.map((chat) => (chat.id === updated.id ? { ...chat, ...updated } : chat)),
      )
    } catch (error) {
      setProjectError(errorMessage(error, 'No se pudo asociar el proyecto al chat.'))
    } finally {
      setProjectSaving(false)
    }
  }

  const closeNewWorkspace = useCallback(() => setNewWorkspaceOpen(false), [])
  const closeDocuments = useCallback(() => setDocumentsOpen(false), [])
  // Coalesce las peticiones de refresco: un tool emite varios eventos por segundo.
  const notifyContextRefresh = useCallback(() => {
    if (contextRefreshTimerRef.current !== null) return
    contextRefreshTimerRef.current = window.setTimeout(() => {
      contextRefreshTimerRef.current = null
      setContextVersion((version) => version + 1)
    }, 350)
  }, [])

  useEffect(
    () => () => {
      if (contextRefreshTimerRef.current !== null) {
        window.clearTimeout(contextRefreshTimerRef.current)
      }
    },
    [],
  )
  const recordLiveTool = useCallback(
    (activity: LiveToolActivity) =>
      setLiveTools((current) => upsertLiveTool(current, activity)),
    [],
  )
  const outletContext = useMemo(
    () => ({
      refreshChats,
      workspaceId: newChatWorkspaceId,
      notifyContextRefresh,
      liveTools,
      recordLiveTool,
    }),
    [refreshChats, newChatWorkspaceId, notifyContextRefresh, liveTools, recordLiveTool],
  )

  async function handleWorkspaceCreated(workspace: Workspace) {
    setNewWorkspaceOpen(false)
    setProjectPickerOpen(false)
    setProjectError(null)
    await refreshWorkspaces()

    if (!chatId) {
      setNewChatWorkspaceId(workspace.id)
      return
    }

    try {
      const updated = await updateChatWorkspace(chatId, workspace.id)
      setChats((current) =>
        current.map((chat) => (chat.id === updated.id ? { ...chat, ...updated } : chat)),
      )
    } catch (error) {
      setProjectError(errorMessage(error, 'No se pudo asociar el proyecto al chat.'))
    }
  }

  function startNewChat() {
    setProjectPickerOpen(false)
    setProjectError(null)
    setNewChatWorkspaceId(null)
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
            <img src="/LogoSz.png" alt="SzAI" className="h-[19px] w-auto" />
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
          <div className="grid gap-1">
            <button
              aria-label="Nuevo chat"
              className={`flex h-10 w-full items-center gap-3 rounded-[var(--radio)] px-3 text-sm font-semibold text-accent transition-colors hover:bg-surface-hover active:scale-[.98] ${
                sidebarCollapsed ? 'justify-center px-0' : ''
              }`}
              onClick={startNewChat}
              title={sidebarCollapsed ? 'Nuevo chat' : undefined}
              type="button"
            >
              <NavigationIcon name="plus" />
              {!sidebarCollapsed && <span>Nuevo chat</span>}
            </button>
            <button
              aria-haspopup="dialog"
              aria-label="Documentos"
              className={`flex h-[38px] w-full items-center gap-3 rounded-[var(--radio-s)] px-3 text-[13px] text-muted transition-colors hover:bg-surface-hover hover:text-text ${
                sidebarCollapsed ? 'justify-center px-0' : ''
              }`}
              onClick={() => {
                setDocumentsOpen(true)
                void refreshChats()
              }}
              title={sidebarCollapsed ? 'Documentos' : undefined}
              type="button"
            >
              <NavigationIcon name="documents" />
              {!sidebarCollapsed && <span>Documentos</span>}
            </button>
          </div>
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
                  if (confirmDeleteId === chat.id) {
                    return (
                      <div
                        className="flex h-[38px] min-w-0 items-center gap-1 rounded-[var(--radio-s)] bg-surface-raised px-2"
                        key={chat.id}
                      >
                        <span className="min-w-0 flex-1 truncate text-[11px] text-muted">
                          ¿Eliminar «{chat.title}»?
                        </span>
                        <button
                          aria-label="Confirmar eliminación"
                          className="grid h-6 w-6 shrink-0 place-items-center rounded-[var(--radio-s)] text-danger transition-colors hover:bg-surface-hover disabled:opacity-50"
                          disabled={deletingId === chat.id}
                          onClick={() => void removeChat(chat.id)}
                          title="Eliminar"
                          type="button"
                        >
                          <NavigationIcon name="check" />
                        </button>
                        <button
                          aria-label="Cancelar eliminación"
                          className="grid h-6 w-6 shrink-0 place-items-center rounded-[var(--radio-s)] text-muted transition-colors hover:bg-surface-hover hover:text-text"
                          disabled={deletingId === chat.id}
                          onClick={() => setConfirmDeleteId(null)}
                          title="Cancelar"
                          type="button"
                        >
                          <NavigationIcon name="x" />
                        </button>
                      </div>
                    )
                  }
                  return (
                    <div className="group relative min-w-0 overflow-hidden" key={chat.id}>
                      <button
                        aria-current={active ? 'page' : undefined}
                        className={`flex h-[38px] w-full min-w-0 items-center gap-2 rounded-[var(--radio-s)] px-2 pr-8 text-left text-[13px] transition-colors ${
                          active
                            ? 'bg-surface-raised text-text'
                            : 'text-muted hover:bg-surface-hover hover:text-text'
                        }`}
                        onClick={() => navigate(`/chat/${chat.id}`)}
                        title={chat.title}
                        type="button"
                      >
                        <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${active ? 'bg-accent' : 'bg-muted/50'}`} />
                        <span className="truncate">{chat.title}</span>
                      </button>
                      <button
                        aria-label={`Eliminar el chat «${chat.title}»`}
                        className="absolute right-1 top-1/2 grid h-6 w-6 -translate-y-1/2 place-items-center rounded-[var(--radio-s)] text-muted opacity-0 transition-opacity hover:bg-surface-hover hover:text-danger group-focus-within:opacity-100 group-hover:opacity-100 focus-visible:opacity-100"
                        onClick={() => {
                          setConfirmDeleteId(chat.id)
                          setDeleteError(null)
                        }}
                        title="Eliminar chat"
                        type="button"
                      >
                        <NavigationIcon name="trash" />
                      </button>
                    </div>
                  )
                })
              )}
            </nav>
            {deleteError && (
              <p className="mt-2 px-2 text-[11px] leading-relaxed text-danger" role="alert">
                {deleteError}
              </p>
            )}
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
          <div className="project-selector relative flex max-w-[320px] items-center">
            <button
              aria-expanded={projectPickerOpen}
              aria-controls="project-picker"
              aria-label={`Proyecto de esta conversación: ${currentWorkspace?.name ?? 'sin proyecto'}`}
              className="h-9 min-w-0 truncate rounded-l-[var(--radio-s)] border border-line bg-surface px-3 text-xs text-muted transition-colors hover:bg-surface-hover"
              onClick={toggleProjectPicker}
              type="button"
            >
              {currentWorkspace?.name ?? 'Sin proyecto'}
            </button>
            <button
              aria-expanded={projectPickerOpen}
              aria-controls="project-picker"
              aria-label={projectPickerOpen ? 'Cerrar selector de proyecto' : 'Seleccionar proyecto'}
              className="grid h-9 w-9 shrink-0 place-items-center rounded-r-[var(--radio-s)] border border-l-0 border-line bg-surface text-muted transition-colors hover:bg-surface-hover"
              onClick={toggleProjectPicker}
              type="button"
            >
              <svg aria-hidden="true" className="h-3.5 w-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path d="m7 10 5 5 5-5" strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" />
              </svg>
            </button>
            {projectError && !projectPickerOpen && (
              <p
                className="absolute left-1/2 top-[44px] z-20 w-[280px] -translate-x-1/2 rounded-[var(--radio-s)] border border-danger/40 bg-toast-error-bg px-3 py-2 text-xs text-toast-error-text"
                role="alert"
              >
                {projectError}
              </p>
            )}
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
            </button>
          </div>
          <div
            aria-label="Selector de proyecto"
            className="absolute left-1/2 top-[52px] z-10 max-h-[440px] w-[320px] -translate-x-1/2 overflow-y-auto rounded-[var(--radio)] border border-line bg-surface-raised p-1 shadow-xl"
            hidden={!projectPickerOpen}
            id="project-picker"
          >
            <button
              aria-pressed={currentWorkspaceId === null}
              className="flex min-h-8 w-full items-center rounded-[var(--radio-s)] px-3 text-left text-xs text-muted transition-colors hover:bg-surface-hover hover:text-text aria-pressed:bg-surface-hover aria-pressed:text-accent"
              disabled={projectSaving}
              onClick={() => void selectWorkspace(null)}
              type="button"
            >
              Sin proyecto
            </button>
            {workspacesLoading ? (
              <p className="px-3 py-2 text-xs text-muted" role="status">
                Cargando workspaces…
              </p>
            ) : workspacesError ? (
              <div className="grid gap-1 px-3 py-2">
                <p className="text-xs text-danger" role="alert">
                  {workspacesError}
                </p>
                <button
                  className="w-fit text-xs text-accent hover:text-text"
                  onClick={() => {
                    setWorkspacesLoading(true)
                    void refreshWorkspaces()
                  }}
                  type="button"
                >
                  Reintentar
                </button>
              </div>
            ) : workspaces.length === 0 ? (
              <p className="px-3 py-2 text-xs leading-relaxed text-muted">
                Todavía no hay workspaces. Elige una carpeta para crear el primero.
              </p>
            ) : (
              workspaces.map((workspace) => (
                <button
                  aria-pressed={workspace.id === currentWorkspaceId}
                  className="grid min-h-9 w-full items-center rounded-[var(--radio-s)] px-3 py-1 text-left transition-colors hover:bg-surface-hover disabled:cursor-not-allowed disabled:opacity-50 aria-pressed:bg-surface-hover"
                  disabled={!workspace.available || projectSaving}
                  key={workspace.id}
                  onClick={() => void selectWorkspace(workspace.id)}
                  title={workspace.path}
                  type="button"
                >
                  <span className="truncate text-xs text-text">{workspace.name}</span>
                  <span className="truncate font-mono text-[10px] text-muted">
                    {workspace.available ? workspace.path : 'No disponible'}
                  </span>
                </button>
              ))
            )}
            <div className="mt-1 border-t border-line pt-1">
              <button
                className="flex min-h-8 w-full items-center gap-2 rounded-[var(--radio-s)] px-3 text-left text-xs text-accent transition-colors hover:bg-surface-hover disabled:opacity-50"
                disabled={projectSaving}
                onClick={() => {
                  setProjectPickerOpen(false)
                  setNewWorkspaceOpen(true)
                }}
                type="button"
              >
                <NavigationIcon name="plus" />
                Nuevo workspace desde carpeta
              </button>
            </div>
          </div>
        </header>
        <div className="flex min-h-0 flex-1 flex-col overflow-hidden">
          <Outlet
            context={outletContext}
          />
        </div>
      </div>

      {contextOpen && (
        <ContextPanel
          chatId={chatId}
          liveTools={liveTools}
          notifyContextRefresh={notifyContextRefresh}
          onOpenSettings={onOpenSettings}
          refreshToken={contextVersion}
          workspace={currentWorkspace}
        />
      )}
      {documentsOpen && <DocumentsDialog chats={chats} onClose={closeDocuments} />}
      {newWorkspaceOpen && (
        <NewWorkspaceDialog
          initialPath={currentWorkspace?.path}
          onClose={closeNewWorkspace}
          onCreated={(workspace) => void handleWorkspaceCreated(workspace)}
        />
      )}
    </div>
  )
}

export default AppShell
