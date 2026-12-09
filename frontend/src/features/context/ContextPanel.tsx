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
import type { McpServerDefinition } from '../../types/Mcp'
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
    defaultOpen?: boolean
    trailing?: ReactNode
    content: ReactNode
  }[] = [
    {
      id: 'project',
      title: 'Proyecto',
      defaultOpen: true,
      content: workspace ? (
        <div className="grid gap-2">
          <p className="truncate text-xs font-medium text-text" title={workspace.name}>
            {workspace.name}
          </p>
          <p className="truncate font-mono text-[11px] text-muted" title={workspace.path}>
            {workspace.path}
          </p>
          <p className={`text-xs ${workspace.available ? 'text-accent-strong' : 'text-warn'}`}>
            {workspace.available ? 'Disponible' : 'No disponible'}
          </p>
          <div className="flex flex-wrap gap-2">
            <button
              className="h-7 rounded-[var(--radio-s)] border border-line px-2 text-[11px] text-muted transition-colors hover:bg-surface-hover hover:text-text disabled:cursor-not-allowed disabled:opacity-50"
              disabled={!workspace.available || revealing}
              onClick={() => void reveal()}
              type="button"
            >
              Abrir carpeta
            </button>
            <button
              className="h-7 rounded-[var(--radio-s)] border border-line px-2 text-[11px] text-muted transition-colors hover:bg-surface-hover hover:text-text"
              onClick={onOpenSettings}
              type="button"
            >
              Gestionar
            </button>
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
          <div className="flex flex-wrap gap-2">
            <button
              className="h-7 rounded-[var(--radio-s)] border border-line px-2 text-[11px] text-muted transition-colors hover:bg-surface-hover hover:text-text disabled:cursor-not-allowed disabled:opacity-50"
              disabled={changesBusy !== null}
              onClick={() => void undoAll()}
              type="button"
            >
              Deshacer todo
            </button>
            <button
              className="h-7 rounded-[var(--radio-s)] border border-line px-2 text-[11px] text-muted transition-colors hover:bg-surface-hover hover:text-text disabled:cursor-not-allowed disabled:opacity-50"
              disabled={changesBusy !== null}
              onClick={() => void keepAll()}
              type="button"
            >
              Mantener cambios
            </button>
          </div>
          {changesActionError && (
            <p className="text-[11px] leading-relaxed text-danger" role="alert">
              {changesActionError}
            </p>
          )}
          <ul className="grid max-h-52 gap-1.5 overflow-y-auto pr-1">
            {fileChanges.map((entry) => (
              <li className="flex items-stretch gap-1.5" key={entry.path}>
                <button
                  className="grid min-w-0 flex-1 gap-1 rounded-[var(--radio-s)] border border-line bg-bg px-2.5 py-2 text-left transition-colors hover:bg-surface-hover"
                  onClick={() => setSelectedChange(entry)}
                  title={entry.path}
                  type="button"
                >
                  <span className="truncate text-xs text-text">{entry.path}</span>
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
                  <button
                    className="shrink-0 rounded-[var(--radio-s)] border border-line px-2 text-[10px] text-muted transition-colors hover:bg-surface-hover hover:text-text disabled:cursor-not-allowed disabled:opacity-50"
                    disabled={changesBusy !== null}
                    onClick={() => void undoOne(entry.path)}
                    type="button"
                  >
                    Deshacer
                  </button>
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
                <li className="flex items-center gap-2 text-xs text-muted" key={server.name}>
                  <span
                    className={`h-1.5 w-1.5 shrink-0 rounded-full ${
                      server.server.disabled ? 'bg-muted/40' : 'bg-accent-strong'
                    }`}
                  />
                  <span className="truncate" title={server.name}>
                    {server.name}
                  </span>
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
        <button
          className="rounded-[var(--radio-s)] px-1.5 py-1 text-[11px] text-muted transition-colors hover:bg-surface-hover hover:text-text"
          onClick={() => setReload((value) => value + 1)}
          type="button"
        >
          Actualizar
        </button>
      </div>
      <div className="grid gap-4">
        {sections.map((section) => (
          <Collapsible
            defaultOpen={section.defaultOpen}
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
