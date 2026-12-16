import { useEffect, useRef, useState } from 'react'

import {
  createAgent,
  getAgent,
  listAgentPermissions,
  listAgents,
  proposeAgent,
  updateAgent,
  type AgentSummary,
  type ToolSummary,
} from '../../api/agents'
import { listModels } from '../../api/models'
import AgentConfigForm from '../../components/AgentConfigForm'
import {
  agentConfigFrom,
  agentConfigToPayload,
  type AgentConfigValue,
} from '../../lib/agentConfig'

const MODEL_SELECTION_STORAGE_KEY = 'szclient.chat.model'

type Mode = 'list' | 'edit' | 'create'

function errorMessage(error: unknown): string {
  return error instanceof Error
    ? error.message
    : 'Ocurrió un error inesperado. Inténtalo de nuevo.'
}

function specializedAgents(agents: AgentSummary[]): AgentSummary[] {
  return agents.filter((agent) => agent.agent_type === 'specialized')
}

export default function AgentSettings() {
  const [agents, setAgents] = useState<AgentSummary[]>([])
  const [tools, setTools] = useState<ToolSummary[]>([])
  const [loading, setLoading] = useState(true)
  const [detailLoading, setDetailLoading] = useState(false)
  const [generating, setGenerating] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [mode, setMode] = useState<Mode>('list')
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [config, setConfig] = useState<AgentConfigValue | null>(null)
  const [description, setDescription] = useState('')
  const viewRequestRef = useRef(0)

  useEffect(() => {
    let active = true
    void Promise.all([listAgents(), listAgentPermissions()])
      .then(([loadedAgents, permissions]) => {
        if (!active) return
        setAgents(specializedAgents(loadedAgents))
        setTools(permissions.tools)
      })
      .catch((loadError: unknown) => {
        if (active) setError(errorMessage(loadError))
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  async function returnToList() {
    viewRequestRef.current += 1
    setMode('list')
    setSelectedId(null)
    setConfig(null)
    setDescription('')
    setError('')
    try {
      setAgents(specializedAgents(await listAgents()))
    } catch (loadError) {
      setError(errorMessage(loadError))
    }
  }

  function startCreate() {
    viewRequestRef.current += 1
    setMode('create')
    setSelectedId(null)
    setConfig(null)
    setDescription('')
    setError('')
  }

  async function openEditor(agentId: string) {
    const requestId = viewRequestRef.current + 1
    viewRequestRef.current = requestId
    setMode('edit')
    setSelectedId(agentId)
    setConfig(null)
    setError('')
    setDetailLoading(true)
    try {
      const detail = await getAgent(agentId)
      if (viewRequestRef.current !== requestId) return
      setConfig(agentConfigFrom(detail))
    } catch (loadError) {
      if (viewRequestRef.current === requestId) setError(errorMessage(loadError))
    } finally {
      if (viewRequestRef.current === requestId) setDetailLoading(false)
    }
  }

  async function generateProposal() {
    const text = description.trim()
    if (!text) {
      setError('Describe el agente que quieres crear.')
      return
    }

    const requestId = viewRequestRef.current + 1
    viewRequestRef.current = requestId
    setError('')
    setGenerating(true)
    try {
      let model: string | null = window.localStorage.getItem(MODEL_SELECTION_STORAGE_KEY)
      if (!model) {
        const availableModels = await listModels()
        model = availableModels[0]?.id ?? null
        if (!model) {
          setError('No hay modelos disponibles para generar la propuesta.')
          return
        }
      }
      const proposal = await proposeAgent(text, model)
      if (viewRequestRef.current !== requestId) return
      setConfig(agentConfigFrom(proposal))
    } catch (proposalError) {
      if (viewRequestRef.current === requestId) setError(errorMessage(proposalError))
    } finally {
      if (viewRequestRef.current === requestId) setGenerating(false)
    }
  }

  async function save() {
    if (!config) return
    if (!config.name.trim() || !config.description.trim() || !config.system_prompt.trim()) {
      setError('Completa el nombre, la descripción y el prompt del agente.')
      return
    }

    setSaving(true)
    setError('')
    try {
      const payload = agentConfigToPayload(config)
      if (mode === 'edit' && selectedId) {
        await updateAgent(selectedId, payload)
      } else {
        await createAgent(payload)
      }
      await returnToList()
    } catch (saveError) {
      setError(errorMessage(saveError))
    } finally {
      setSaving(false)
    }
  }

  const errorBox = error ? (
    <p
      className="rounded-[var(--radio-s)] border border-danger/40 bg-toast-error-bg px-3 py-2 text-xs text-toast-error-text"
      role="alert"
    >
      {error}
    </p>
  ) : null

  if (mode === 'list') {
    return (
      <section aria-labelledby="agents-title" className="grid content-start gap-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h3 className="text-sm font-semibold" id="agents-title">
              Agentes
            </h3>
            <p className="mt-2 text-sm leading-relaxed text-muted">
              Subagentes disponibles para el chat. Edita su prompt y permisos o crea uno nuevo a
              partir de una descripción.
            </p>
          </div>
          <button
            className="rounded-[var(--radio-s)] bg-accent px-3 py-2 text-xs font-semibold text-send-text transition-colors hover:bg-send-hover"
            onClick={startCreate}
            type="button"
          >
            Crear agente
          </button>
        </div>

        {errorBox}

        {loading ? (
          <p className="text-sm text-muted" role="status">
            Cargando agentes…
          </p>
        ) : agents.length === 0 ? (
          <p className="text-sm text-muted">
            No hay subagentes configurados. Crea el primero con «Crear agente».
          </p>
        ) : (
          <ul className="grid content-start gap-2">
            {agents.map((agent) => (
              <li key={agent.id}>
                <button
                  className="w-full rounded-[var(--radio)] border border-line bg-bg p-3 text-left transition-colors hover:bg-surface-hover"
                  onClick={() => void openEditor(agent.id)}
                  type="button"
                >
                  <span className="flex items-center justify-between gap-3">
                    <span className="text-sm font-medium text-text">{agent.name}</span>
                    <span
                      className={`shrink-0 text-[11px] ${agent.enabled ? 'text-accent-strong' : 'text-warn'}`}
                    >
                      {agent.enabled ? 'Habilitado' : 'Deshabilitado'}
                    </span>
                  </span>
                  {agent.specialty && (
                    <span className="mt-1 block text-xs text-muted">{agent.specialty}</span>
                  )}
                  <span className="mt-1 block text-xs leading-relaxed text-muted">
                    {agent.description}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
    )
  }

  const editing = mode === 'edit'

  return (
    <section aria-labelledby="agents-title" className="grid content-start gap-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold" id="agents-title">
            {editing ? 'Editar agente' : 'Nuevo agente'}
          </h3>
          <p className="mt-1 text-xs text-muted">
            {editing
              ? 'Ajusta el prompt, los permisos y el estado del subagente.'
              : 'Describe el agente; la propuesta es editable antes de guardarse.'}
          </p>
        </div>
        <button
          aria-label="Volver"
          className="grid h-8 w-8 shrink-0 place-items-center rounded-[var(--radio-s)] border border-line text-muted transition-colors hover:bg-surface-hover hover:text-text"
          onClick={() => void returnToList()}
          title="Volver"
          type="button"
        >
          <svg aria-hidden="true" className="h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path d="M19 12H5M12 19l-7-7 7-7" strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" />
          </svg>
        </button>
      </div>

      {errorBox}

      {editing && detailLoading ? (
        <p className="text-sm text-muted" role="status">
          Cargando agente…
        </p>
      ) : !editing && !config ? (
        <div className="grid gap-3">
          <label className="grid gap-1 text-xs text-muted">
            Describe el agente
            <textarea
              className="min-h-32 resize-y rounded-[var(--radio-s)] border border-line bg-surface-raised px-3 py-2 text-sm text-text"
              onChange={(event) => setDescription(event.target.value)}
              placeholder="Ejemplo: revisa cambios de código y señala riesgos de seguridad."
              value={description}
            />
          </label>
          <p className="text-xs leading-relaxed text-muted">
            La propuesta se genera con IA y no se guarda hasta que la confirmes. Después podrás
            editar todos los campos.
          </p>
          <div>
            <button
              className="rounded-[var(--radio-s)] bg-accent px-3 py-2 text-xs font-semibold text-send-text transition-colors hover:bg-send-hover disabled:cursor-not-allowed disabled:opacity-60"
              disabled={generating || !description.trim()}
              onClick={() => void generateProposal()}
              type="button"
            >
              {generating ? 'Generando propuesta…' : 'Generar propuesta'}
            </button>
          </div>
        </div>
      ) : config ? (
        <>
          <AgentConfigForm
            disabled={saving}
            onChange={setConfig}
            tools={tools}
            value={config}
          />
          <div className="flex flex-wrap gap-2">
            <button
              className="rounded-[var(--radio-s)] bg-accent px-3 py-2 text-xs font-semibold text-send-text transition-colors hover:bg-send-hover disabled:cursor-not-allowed disabled:opacity-60"
              disabled={saving}
              onClick={() => void save()}
              type="button"
            >
              {saving ? 'Guardando…' : editing ? 'Guardar cambios' : 'Crear agente'}
            </button>
            <button
              aria-label="Cancelar"
              className="grid h-8 w-8 shrink-0 place-items-center rounded-[var(--radio-s)] border border-line text-muted transition-colors hover:bg-surface-hover hover:text-text disabled:cursor-not-allowed disabled:opacity-60"
              disabled={saving}
              onClick={() => void returnToList()}
              title="Cancelar"
              type="button"
            >
              <svg aria-hidden="true" className="h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path d="m6 6 12 12M18 6 6 18" strokeLinecap="round" strokeWidth="2" />
              </svg>
            </button>
          </div>
        </>
      ) : null}
    </section>
  )
}
