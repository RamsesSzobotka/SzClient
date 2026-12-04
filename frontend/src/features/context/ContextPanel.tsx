import { useEffect, useState, type ReactNode } from 'react'

import { listTools, type ToolSummary } from '../../api/agents'
import { listAgentRuns, type AgentRun } from '../../api/chat'
import { listMcpServers } from '../../api/mcp'
import {
  listWorkspaceChanges,
  revealWorkspace,
  type Workspace,
  type WorkspaceChange,
} from '../../api/workspaces'
import { diffStats } from '../../lib/diff'
import type { McpServerDefinition } from '../../types/Mcp'
import DiffDialog from './DiffDialog'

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

function Section({
  id,
  title,
  children,
}: {
  id: string
  title: string
  children: ReactNode
}) {
  return (
    <section aria-labelledby={`context-${id}-title`}>
      <h3
        className="text-[10px] font-bold uppercase tracking-[.12em] text-muted"
        id={`context-${id}-title`}
      >
        {title}
      </h3>
      <div className="mt-3">{children}</div>
    </section>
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
}

export default function ContextPanel({
  chatId,
  workspace,
  refreshToken,
  onOpenSettings,
}: ContextPanelProps) {
  const [loadedChanges, setLoadedChanges] = useState<{
    key: string
    items: WorkspaceChange[]
    error: string | null
  } | null>(null)
  const [servers, setServers] = useState<McpServerDefinition[]>([])
  const [tools, setTools] = useState<ToolSummary[]>([])
  const [toolsLoading, setToolsLoading] = useState(true)
  const [toolsError, setToolsError] = useState<string | null>(null)
  const [loadedRuns, setLoadedRuns] = useState<{
    key: string
    items: AgentRun[]
    error: string | null
  } | null>(null)
  const [selectedChange, setSelectedChange] = useState<WorkspaceChange | null>(null)
  const [revealing, setRevealing] = useState(false)
  const [revealError, setRevealError] = useState<string | null>(null)
  const [reload, setReload] = useState(0)

  const changesKey = workspace ? `${workspace.id}:${refreshToken}:${reload}` : null
  const changes = loadedChanges?.key === changesKey ? loadedChanges.items : []
  const changesError = loadedChanges?.key === changesKey ? loadedChanges.error : null
  const changesLoading = changesKey !== null && loadedChanges?.key !== changesKey
  const runsKey = chatId ? `${chatId}:${refreshToken}:${reload}` : null
  const runs = loadedRuns?.key === runsKey ? loadedRuns.items : []
  const runsError = loadedRuns?.key === runsKey ? loadedRuns.error : null
  const runsLoading = runsKey !== null && loadedRuns?.key !== runsKey

  useEffect(() => {
    if (!workspace) return

    const key = `${workspace.id}:${refreshToken}:${reload}`
    let active = true
    void listWorkspaceChanges(workspace.id)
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
  }, [workspace, refreshToken, reload])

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
    void Promise.allSettled([listMcpServers(), listTools()])
      .then(([serverResult, toolResult]) => {
        if (!active) return
        if (serverResult.status === 'fulfilled') {
          setServers(serverResult.value)
        } else {
          setToolsError(errorMessage(serverResult.reason, 'No se pudieron cargar los servidores MCP.'))
        }
        if (toolResult.status === 'fulfilled') {
          setTools(toolResult.value)
        } else {
          setToolsError(errorMessage(toolResult.reason, 'No se pudieron cargar las herramientas.'))
        }
      })
      .finally(() => {
        if (active) setToolsLoading(false)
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

  const childRuns = runs.filter((run) => run.parent_run_id !== null)
  const sections = [
    {
      id: 'project',
      title: 'Proyecto',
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
      content: changesLoading ? (
        <p className="text-xs text-muted" role="status">
          Cargando cambios…
        </p>
      ) : changesError ? (
        <p className="text-xs leading-relaxed text-danger" role="alert">
          {changesError}
        </p>
      ) : changes.length === 0 ? (
        <Empty>Sin cambios registrados.</Empty>
      ) : (
        <ul className="grid gap-1.5">
          {changes.map((change) => {
            const stats = diffStats(change.diff)
            return (
              <li key={change.id}>
                <button
                  className="grid w-full gap-1 rounded-[var(--radio-s)] border border-line bg-bg px-2.5 py-2 text-left transition-colors hover:bg-surface-hover"
                  onClick={() => setSelectedChange(change)}
                  title={change.path}
                  type="button"
                >
                  <span className="truncate text-xs text-text">{change.path}</span>
                  <span className="flex items-center justify-between gap-2 text-[10px] text-muted">
                    <span>{CHANGE_ACTION_LABELS[change.action] ?? change.action}</span>
                    {change.diff !== null && (
                      <span className="font-mono">
                        <span className="text-diff-add">+{stats.additions}</span>{' '}
                        <span className="text-diff-del">−{stats.deletions}</span>
                      </span>
                    )}
                  </span>
                </button>
              </li>
            )
          })}
        </ul>
      ),
    },
    {
      id: 'tools',
      title: 'MCP / Herramientas',
      content: toolsLoading ? (
        <p className="text-xs text-muted" role="status">
          Cargando herramientas…
        </p>
      ) : (
        <div className="grid gap-3">
          {toolsError && (
            <p className="text-[11px] leading-relaxed text-danger" role="alert">
              {toolsError}
            </p>
          )}
          <div className="grid gap-1.5">
            {servers.length === 0 ? (
              <Empty>No hay servidores MCP configurados.</Empty>
            ) : (
              servers.map((server) => (
                <p className="flex items-center gap-2 text-xs text-muted" key={server.name}>
                  <span
                    className={`h-1.5 w-1.5 shrink-0 rounded-full ${
                      server.server.disabled ? 'bg-muted/40' : 'bg-accent-strong'
                    }`}
                  />
                  <span className="truncate" title={server.name}>
                    {server.name}
                  </span>
                </p>
              ))
            )}
          </div>
          <div className="grid gap-1.5">
            {tools.length === 0 ? (
              <Empty>No hay herramientas disponibles.</Empty>
            ) : (
              tools.map((tool) => (
                <p className="flex items-center gap-2 text-xs text-muted" key={tool.name}>
                  <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-accent-strong" />
                  <span className="truncate" title={tool.description}>
                    {tool.name}
                  </span>
                </p>
              ))
            )}
          </div>
        </div>
      ),
    },
    {
      id: 'runs',
      title: 'Subagentes',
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
        <ul className="grid gap-1.5">
          {childRuns.map((run) => (
            <li
              className="grid gap-1 rounded-[var(--radio-s)] border border-line bg-bg px-2.5 py-2"
              key={run.id}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="truncate text-xs text-text">{run.agent_name}</span>
                <span
                  className={`shrink-0 text-[10px] ${
                    RUN_STATUS_CLASSES[run.status] ?? 'text-muted'
                  }`}
                >
                  {RUN_STATUS_LABELS[run.status] ?? run.status}
                </span>
              </div>
              <p className="truncate text-[11px] text-muted" title={run.task}>
                {run.task}
              </p>
              <span className="font-mono text-[10px] text-muted">
                {formatDuration(run.duration_ms)}
              </span>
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
      <div className="grid gap-6">
        {sections.map((section) => (
          <Section id={section.id} key={section.id} title={section.title}>
            {section.content}
          </Section>
        ))}
      </div>
      {selectedChange && (
        <DiffDialog change={selectedChange} onClose={() => setSelectedChange(null)} />
      )}
    </aside>
  )
}
