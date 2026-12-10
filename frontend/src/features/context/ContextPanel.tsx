import { useEffect, useState, type ReactNode } from 'react'

import { listAgentRuns, type AgentRun } from '../../api/chat'
import { listMcpServers } from '../../api/mcp'
import {
  keepWorkspaceChanges,
  listWorkspaceChanges,
  revertWorkspaceChange,
  revealWorkspace,
  type Workspace,
  type WorkspaceChange,
} from '../../api/workspaces'
import { diffStats, stripFileHeaders, type FileChange } from '../../lib/diff'
import type { LiveToolActivityMap } from '../../hooks/liveToolActivity'
import type { McpServerDefinition, McpServerStatus } from '../../types/Mcp'
import Collapsible from './Collapsible'
import DiffDialog from './DiffDialog'
import SubagentDialog from './SubagentDialog'

const RUN_STATUS_LABELS: Record<string, string> = {
  running: 'Ejecutando',
  completed: 'Completado',
  interrupted: 'Interrumpido',
  error: 'Error',
}

const RUN_STATUS_CLASSES: Record<string, string> = {
  running: 'text-warn',
  completed: 'text-accent-strong',
  interrupted: 'text-muted',
  error: 'text-danger',
}

const CHANGE_ACTION_LABELS: Record<string, string> = {
  write: 'Escritura',
  edit: 'Edición',
  delete: 'Eliminación',
  create_directory: 'Carpeta creada',
}

const MCP_STATUS_LABELS: Record<McpServerStatus, string> = {
  connected: 'Conectado',
  connecting: 'Conectando',
  disabled: 'Deshabilitado',
  error: 'Error',
}

const MCP_STATUS_CLASSES: Record<McpServerStatus, string> = {
  connected: 'text-accent-strong',
  connecting: 'text-warn',
  disabled: 'text-muted',
  error: 'text-danger',
}

const MCP_STATUS_DOTS: Record<McpServerStatus, string> = {
  connected: 'bg-accent-strong',
  connecting: 'bg-warn',
  disabled: 'bg-muted/40',
  error: 'bg-danger',
}

function errorMessage(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback
}

function formatDuration(durationMs: number | null): string {
  if (durationMs === null) return '—'
  if (durationMs < 1000) return `${durationMs} ms`
  return `${(durationMs / 1000).toFixed(1)} s`
}

function aggregateChanges(changes: WorkspaceChange[]): FileChange[] {
  const entries: FileChange[] = []
  const byPath = new Map<string, FileChange>()
  for (const change of changes) {
    if (change.action === 'create_directory') continue
    const existing = byPath.get(change.path)
    if (!existing) {
      const stats = diffStats(change.diff)
      const entry: FileChange = {
        path: change.path,
        action: change.action,
        diff: change.diff,
        additions: stats.additions,
        deletions: stats.deletions,
        canRevert: change.action !== 'create_directory',
      }
      byPath.set(change.path, entry)
      entries.push(entry)
      continue
    }
    if (change.diff) {
      existing.diff = existing.diff
        ? `${existing.diff}\n${stripFileHeaders(change.diff)}`
        : change.diff
    }
    const stats = diffStats(change.diff)
    existing.additions += stats.additions
    existing.deletions += stats.deletions
    if (change.action !== 'create_directory') existing.canRevert = true
  }
  return entries
}


const ICON_PATHS = {
  folder: (
    <path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z" />
  ),
  'folder-open': (
    <path d="m6 14 1.5-2.9A2 2 0 0 1 9.24 10H20a2 2 0 0 1 1.94 2.5l-1.54 6a2 2 0 0 1-1.95 1.5H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h3.9a2 2 0 0 1 1.69.9l.81 1.2a2 2 0 0 0 1.67.9H18a2 2 0 0 1 2 2v2" />
  ),
  settings: (
    <>
      <path d="M12 8.5a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7Z" />
      <path d="m19.4 15 .1.1a1.7 1.7 0 0 1-2.4 2.4l-.1-.1a1.7 1.7 0 0 0-2.9 1.2v.2a1.7 1.7 0 0 1-3.4 0v-.2a1.7 1.7 0 0 0-2.9-1.2l-.1.1a1.7 1.7 0 0 1-2.4-2.4l.1-.1a1.7 1.7 0 0 0-1.2-2.9H4a1.7 1.7 0 0 1 0-3.4h.2a1.7 1.7 0 0 0 1.2-2.9l-.1-.1a1.7 1.7 0 0 1 2.4-2.4l.1.1a1.7 1.7 0 0 0 2.9-1.2V2a1.7 1.7 0 0 1 3.4 0v.2a1.7 1.7 0 0 0 2.9 1.2l.1-.1a1.7 1.7 0 0 1 2.4 2.4l-.1.1a1.7 1.7 0 0 0 1.2 2.9h.2a1.7 1.7 0 0 1 0 3.4h-.2a1.7 1.7 0 0 0-1.2 2.9Z" />
    </>
  ),
  'file-diff': (
    <>
      <path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z" />
      <path d="M14 2v4a2 2 0 0 0 2 2h4" />
      <path d="M9 12h6M9 16h4" />
    </>
  ),
  server: (
    <>
      <rect height="8" rx="2" ry="2" width="20" x="2" y="2" />
      <rect height="8" rx="2" ry="2" width="20" x="2" y="14" />
      <path d="M6 6h.01M6 18h.01" />
    </>
  ),
  bot: (
    <>
      <path d="M12 8V4H8" />
      <rect height="12" rx="2" width="16" x="4" y="8" />
      <path d="M2 14h2M20 14h2M15 13v2M9 13v2" />
    </>
  ),
  'undo-2': (
    <>
      <path d="M9 14 4 9l5-5" />
      <path d="M4 9h10.5a5.5 5.5 0 0 1 5.5 5.5v0a5.5 5.5 0 0 1-5.5 5.5H11" />
    </>
  ),
  'rotate-ccw': (
    <>
      <path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" />
      <path d="M3 3v5h5" />
    </>
  ),
  check: <path d="M20 6 9 17l-5-5" />,
  refresh: (
    <>
      <path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8" />
      <path d="M21 3v5h-5" />
      <path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16" />
      <path d="M3 21v-5h5" />
    </>
  ),
} as const

type IconName = keyof typeof ICON_PATHS

function Icon({ name, className = 'h-3.5 w-3.5' }: { name: IconName; className?: string }) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      fill="none"
      stroke="currentColor"
      strokeLinecap="round"
      strokeLinejoin="round"
      strokeWidth="1.8"
      viewBox="0 0 24 24"
    >
      {ICON_PATHS[name]}
    </svg>
  )
}

interface IconButtonProps {
  label: string
  children: ReactNode
  onClick: () => void
  disabled?: boolean
  className?: string
}

function IconButton({
  label,
  children,
  onClick,
  disabled = false,
  className = '',
}: IconButtonProps) {
  return (
    <button
      aria-label={label}
      className={`grid h-[26px] w-[26px] shrink-0 place-items-center rounded-[var(--radio-s)] text-muted transition-colors hover:bg-surface-hover hover:text-text disabled:cursor-not-allowed disabled:opacity-50 ${className}`}
      disabled={disabled}
      onClick={onClick}
      title={label}
      type="button"
    >
      {children}
    </button>
  )
}

function Empty({ children }: { children: ReactNode }) {
  return <p className="text-xs leading-relaxed text-muted">{children}</p>
}

interface ContextPanelProps {
  chatId: string | null
  workspace: Workspace | null
  refreshToken: number
  onOpenSettings: () => void
  notifyContextRefresh: () => void
  liveTools: LiveToolActivityMap
}

export default function ContextPanel({
  chatId,
  workspace,
  refreshToken,
  onOpenSettings,
  notifyContextRefresh,
  liveTools,
}: ContextPanelProps) {
  const [loadedChanges, setLoadedChanges] = useState<{
    key: string
    items: WorkspaceChange[]
    error: string | null
  } | null>(null)
  const [servers, setServers] = useState<McpServerDefinition[]>([])
  const [serversError, setServersError] = useState<string | null>(null)
  const [loadedRuns, setLoadedRuns] = useState<{
    key: string
    items: AgentRun[]
    error: string | null
  } | null>(null)
  const [selectedChange, setSelectedChange] = useState<FileChange | null>(null)
  const [selectedRun, setSelectedRun] = useState<AgentRun | null>(null)
  const [revealing, setRevealing] = useState(false)
  const [revealError, setRevealError] = useState<string | null>(null)
  const [changesBusy, setChangesBusy] = useState<string | null>(null)
  const [changesActionError, setChangesActionError] = useState<string | null>(null)
  const [reload, setReload] = useState(0)

  const changesKey =
    workspace && chatId ? `${workspace.id}:${chatId}:${refreshToken}:${reload}` : null
  const changes = loadedChanges?.key === changesKey ? loadedChanges.items : []
  const changesError = loadedChanges?.key === changesKey ? loadedChanges.error : null
  const changesLoading = changesKey !== null && loadedChanges?.key !== changesKey
  const fileChanges = aggregateChanges(changes)
  const runsKey = chatId ? `${chatId}:${refreshToken}:${reload}` : null
  const runs = loadedRuns?.key === runsKey ? loadedRuns.items : []
  const runsError = loadedRuns?.key === runsKey ? loadedRuns.error : null
  const runsLoading = runsKey !== null && loadedRuns?.key !== runsKey

  useEffect(() => {
    if (!workspace || !chatId) return

    const key = `${workspace.id}:${chatId}:${refreshToken}:${reload}`
    let active = true
    void listWorkspaceChanges(workspace.id, chatId)
      .then((items) => {
        if (active) setLoadedChanges({ key, items, error: null })
      })
      .catch((error: unknown) => {
        if (active) {
          setLoadedChanges({
            key,
            items: [],
            error: errorMessage(error, 'No se pudieron cargar los cambios.'),
          })
        }
      })

    return () => {
      active = false
    }
  }, [workspace, chatId, refreshToken, reload])

  useEffect(() => {
    if (!chatId) return

    const key = `${chatId}:${refreshToken}:${reload}`
    let active = true
    void listAgentRuns(chatId)
      .then((items) => {
        if (active) setLoadedRuns({ key, items, error: null })
      })
      .catch((error: unknown) => {
        if (active) {
          setLoadedRuns({
            key,
            items: [],
            error: errorMessage(error, 'No se pudieron cargar los subagentes.'),
          })
        }
      })

    return () => {
      active = false
    }
  }, [chatId, refreshToken, reload])

  useEffect(() => {
    let active = true
    void listMcpServers()
      .then((items) => {
        if (active) setServers(items)
      })
      .catch((error: unknown) => {
        if (active) {
          setServersError(
            errorMessage(error, 'No se pudieron cargar los servidores MCP.'),
          )
        }
      })

    return () => {
      active = false
    }
  }, [])

  async function reveal() {
    if (!workspace || revealing) return
    setRevealing(true)
    setRevealError(null)
    try {
      await revealWorkspace(workspace.id)
    } catch (error) {
      setRevealError(errorMessage(error, 'No se pudo abrir la carpeta.'))
    } finally {
      setRevealing(false)
    }
  }

  async function undoOne(path: string) {
    if (!workspace || !chatId || changesBusy) return
    if (!window.confirm(`¿Deshacer los cambios en «${path}»?`)) return
    setChangesBusy(path)
    setChangesActionError(null)
    try {
      await revertWorkspaceChange(workspace.id, chatId, path)
      setSelectedChange((current) => (current?.path === path ? null : current))
      notifyContextRefresh()
    } catch (error) {
      setChangesActionError(
        errorMessage(error, 'No se pudieron deshacer los cambios del archivo.'),
      )
    } finally {
      setChangesBusy(null)
    }
  }

  async function undoAll() {
    if (!workspace || !chatId || changesBusy) return
    if (!window.confirm('¿Deshacer todos los cambios de esta sesión?')) return
    setChangesBusy('all')
    setChangesActionError(null)
    try {
      await revertWorkspaceChange(workspace.id, chatId)
      setSelectedChange(null)
      notifyContextRefresh()
    } catch (error) {
      setChangesActionError(
        errorMessage(error, 'No se pudieron deshacer los cambios.'),
      )
    } finally {
      setChangesBusy(null)
    }
  }

  async function keepAll() {
    if (!workspace || !chatId || changesBusy) return
    if (!window.confirm('¿Mantener los cambios? Dejarán de aparecer en el panel.')) {
      return
    }
    setChangesBusy('keep')
    setChangesActionError(null)
    try {
      await keepWorkspaceChanges(workspace.id, chatId)
      setSelectedChange(null)
      notifyContextRefresh()
    } catch (error) {
      setChangesActionError(
        errorMessage(error, 'No se pudieron mantener los cambios.'),
      )
    } finally {
      setChangesBusy(null)
    }
  }

  const childRuns = runs.filter((run) => run.parent_run_id !== null)
  const runningRuns = childRuns.filter((run) => run.status === 'running').length
  const sections: {
    id: string
    title: string
    icon: ReactNode
    defaultOpen?: boolean
    trailing?: ReactNode
    content: ReactNode
  }[] = [
    {
      id: 'project',
      title: 'Proyecto',
      icon: <Icon name="folder" />,
      defaultOpen: true,
      content: workspace ? (
        <div className="grid gap-2">
          <div className="flex items-start justify-between gap-2">
            <div className="grid min-w-0 gap-1.5">
              <p className="flex items-center gap-1.5 text-xs font-medium text-text" title={workspace.name}>
                <Icon className="h-3.5 w-3.5 shrink-0 text-muted" name="folder" />
                <span className="truncate">{workspace.name}</span>
              </p>
              <p
                className="truncate font-mono text-[11px] text-muted"
                title={workspace.path}
              >
                {workspace.path}
              </p>
              <p
                className={`flex items-center gap-1.5 text-[10px] ${
                  workspace.available ? 'text-accent-strong' : 'text-warn'
                }`}
              >
                <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-current" />
                {workspace.available ? 'Disponible' : 'No disponible'}
              </p>
            </div>
            <div className="flex shrink-0 items-center gap-0.5">
              <IconButton
                disabled={!workspace.available || revealing}
                label="Abrir carpeta"
                onClick={() => void reveal()}
              >
                <Icon name="folder-open" />
              </IconButton>
              <IconButton label="Gestionar proyecto" onClick={onOpenSettings}>
                <Icon name="settings" />
              </IconButton>
            </div>
          </div>
          {revealError && (
            <p className="text-[11px] leading-relaxed text-danger" role="alert">
              {revealError}
            </p>
          )}
        </div>
      ) : (
        <Empty>Esta conversación aún no tiene un proyecto asignado.</Empty>
      ),
    },
    {
      id: 'changes',
      title: 'Archivos cambiados',
      icon: <Icon name="file-diff" />,
      defaultOpen: true,
      trailing:
        fileChanges.length > 0 ? (
          <span className="text-[10px] font-normal text-muted">{fileChanges.length}</span>
        ) : null,
      content: changesLoading ? (
        <p className="text-xs text-muted" role="status">
          Cargando cambios…
        </p>
      ) : changesError ? (
        <p className="text-xs leading-relaxed text-danger" role="alert">
          {changesError}
        </p>
      ) : fileChanges.length === 0 ? (
        <Empty>Sin cambios registrados.</Empty>
      ) : (
        <div className="grid gap-1.5">
          <div className="flex items-center justify-end gap-0.5">
            <IconButton
              disabled={changesBusy !== null}
              label="Deshacer todos los cambios de esta sesión"
              onClick={() => void undoAll()}
            >
              <Icon name="rotate-ccw" />
            </IconButton>
            <IconButton
              disabled={changesBusy !== null}
              label="Mantener todos los cambios"
              onClick={() => void keepAll()}
            >
              <Icon name="check" />
            </IconButton>
          </div>
          {changesActionError && (
            <p className="text-[11px] leading-relaxed text-danger" role="alert">
              {changesActionError}
            </p>
          )}
          <ul className="grid max-h-52 gap-1.5 overflow-y-auto pr-1">
            {fileChanges.map((entry) => (
              <li className="flex items-center gap-1" key={entry.path}>
                <button
                  className="grid min-w-0 flex-1 gap-1 rounded-[var(--radio-s)] border border-line bg-bg px-2.5 py-2 text-left transition-colors hover:bg-surface-hover"
                  onClick={() => setSelectedChange(entry)}
                  title={entry.path}
                  type="button"
                >
                  <span className="flex items-center gap-1.5">
                    <Icon className="h-3.5 w-3.5 shrink-0 text-muted" name="file-diff" />
                    <span className="truncate text-xs text-text">{entry.path}</span>
                  </span>
                  <span className="flex items-center justify-between gap-2 text-[10px] text-muted">
                    <span>{CHANGE_ACTION_LABELS[entry.action] ?? entry.action}</span>
                    {entry.diff !== null && (
                      <span className="font-mono">
                        <span className="text-diff-add">+{entry.additions}</span>{' '}
                        <span className="text-diff-del">−{entry.deletions}</span>
                      </span>
                    )}
                  </span>
                </button>
                {entry.canRevert && (
                  <IconButton
                    disabled={changesBusy !== null}
                    label={`Deshacer los cambios en ${entry.path}`}
                    onClick={() => void undoOne(entry.path)}
                  >
                    <Icon name="undo-2" />
                  </IconButton>
                )}
              </li>
            ))}
          </ul>
        </div>
      ),
    },
    {
      id: 'mcp',
      title: 'MCP',
      icon: <Icon name="server" />,
      trailing:
        servers.length > 0 ? (
          <span className="text-[10px] font-normal text-muted">{servers.length}</span>
        ) : null,
      content: (
        <div className="grid gap-1.5">
          {serversError && (
            <p className="text-[11px] leading-relaxed text-danger" role="alert">
              {serversError}
            </p>
          )}
          {servers.length === 0 ? (
            <Empty>No hay servidores MCP configurados.</Empty>
          ) : (
            <ul className="grid max-h-52 gap-1.5 overflow-y-auto pr-1">
              {servers.map((server) => (
                <li className="grid gap-0.5" key={server.name}>
                  <span className="flex items-center gap-2">
                    <span
                      className={`h-1.5 w-1.5 shrink-0 rounded-full ${MCP_STATUS_DOTS[server.status]}`}
                    />
                    <span className="truncate text-xs text-text" title={server.name}>
                      {server.name}
                    </span>
                    <span
                      className={`ml-auto shrink-0 text-[10px] ${MCP_STATUS_CLASSES[server.status]}`}
                    >
                      {MCP_STATUS_LABELS[server.status]}
                    </span>
                  </span>
                  {(server.status === 'connected' || server.error) && (
                    <span
                      className={`truncate pl-3.5 text-[10px] ${server.error ? 'text-danger' : 'text-muted'}`}
                      title={server.error ?? undefined}
                    >
                      {server.error ?? `${server.tools.length} herramientas`}
                    </span>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>
      ),
    },
    {
      id: 'runs',
      title: 'Subagentes',
      icon: <Icon name="bot" />,
      trailing:
        runningRuns > 0 ? (
          <span className="flex items-center gap-1.5 text-[10px] font-normal text-warn">
            <span className="h-2 w-2 animate-pulse rounded-[2px] bg-warn" />
            {runningRuns}
          </span>
        ) : childRuns.length > 0 ? (
          <span className="text-[10px] font-normal text-muted">{childRuns.length}</span>
        ) : null,
      content: runsLoading ? (
        <p className="text-xs text-muted" role="status">
          Cargando ejecuciones…
        </p>
      ) : runsError ? (
        <p className="text-xs leading-relaxed text-danger" role="alert">
          {runsError}
        </p>
      ) : childRuns.length === 0 ? (
        <Empty>Sin subagentes en esta conversación.</Empty>
      ) : (
        <ul className="grid max-h-52 gap-1.5 overflow-y-auto pr-1">
          {childRuns.map((run) => (
            <li key={run.id}>
              <button
                className="grid w-full gap-1 rounded-[var(--radio-s)] border border-line bg-bg px-2.5 py-2 text-left transition-colors hover:bg-surface-hover"
                onClick={() => setSelectedRun(run)}
                type="button"
              >
                <span className="flex items-center justify-between gap-2">
                  <span className="truncate text-xs text-text">{run.agent_name}</span>
                  <span
                    className={`flex shrink-0 items-center gap-1.5 text-[10px] ${
                      RUN_STATUS_CLASSES[run.status] ?? 'text-muted'
                    }`}
                  >
                    {run.status === 'running' && (
                      <span className="h-2.5 w-2.5 animate-pulse rounded-[2px] bg-warn" />
                    )}
                    {RUN_STATUS_LABELS[run.status] ?? run.status}
                  </span>
                </span>
                <span className="block truncate text-[11px] text-muted" title={run.task}>
                  {run.task}
                </span>
                <span className="font-mono text-[10px] text-muted">
                  {formatDuration(run.duration_ms)}
                </span>
              </button>
            </li>
          ))}
        </ul>
      ),
    },
  ]

  return (
    <aside
      aria-label="Panel de contexto"
      className="min-h-0 overflow-auto border-l border-line bg-surface px-[var(--pad-panel)] py-5"
    >
      <div className="mb-5 flex items-center justify-between gap-2">
        <h2 className="text-[13px] font-semibold uppercase tracking-[.08em] text-text">
          Contexto
        </h2>
        <IconButton
          label="Actualizar"
          onClick={() => setReload((value) => value + 1)}
        >
          <Icon name="refresh" />
        </IconButton>
      </div>
      <div className="grid gap-4">
        {sections.map((section) => (
          <Collapsible
            defaultOpen={section.defaultOpen}
            icon={section.icon}
            id={section.id}
            key={section.id}
            title={section.title}
            trailing={section.trailing}
          >
            {section.content}
          </Collapsible>
        ))}
      </div>
      {selectedChange && (
        <DiffDialog
          change={selectedChange}
          onClose={() => setSelectedChange(null)}
          onRevert={() => void undoOne(selectedChange.path)}
          reverting={changesBusy === selectedChange.path}
        />
      )}
      {selectedRun && chatId && (
        <SubagentDialog
          chatId={chatId}
          liveTools={liveTools[selectedRun.id] ?? []}
          onClose={() => setSelectedRun(null)}
          run={selectedRun}
        />
      )}
    </aside>
  )
}
