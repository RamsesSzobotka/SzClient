import type { ToolSummary } from '../api/agents'
import { mergeAgentConfig, type AgentConfigPatch, type AgentConfigValue } from '../lib/agentConfig'

const READ_TOOLS = [
  'list_files',
  'read_file',
  'search_files',
  'search_in_files',
  'search_documents',
  'list_agents',
  'get_agent',
  'list_executions',
  'get_execution_result',
]

const WRITE_TOOLS = [
  ...READ_TOOLS,
  'write_file',
  'edit_file',
  'delete_file',
  'create_directory',
]

const COMMAND_TOOLS = [...WRITE_TOOLS, 'run_command']

const PRESETS: { label: string; tools: string[] }[] = [
  { label: 'Solo lectura', tools: READ_TOOLS },
  { label: 'Lectura y escritura', tools: WRITE_TOOLS },
  { label: 'Escritura + comandos', tools: COMMAND_TOOLS },
]

function matchesPreset(selected: string[], preset: string[]): boolean {
  return (
    selected.length === preset.length && preset.every((tool) => selected.includes(tool))
  )
}

export default function AgentConfigForm({
  value,
  onChange,
  tools,
  disabled = false,
}: {
  value: AgentConfigValue
  onChange: (next: AgentConfigValue) => void
  tools: ToolSummary[]
  disabled?: boolean
}) {
  const subagentTools = tools.filter((tool) => tool.available_to_subagents)
  const activePreset = PRESETS.find((preset) => matchesPreset(value.allowed_tools, preset.tools))

  function update(patch: AgentConfigPatch) {
    onChange(mergeAgentConfig(value, patch))
  }

  function toggleTool(name: string, checked: boolean) {
    update({
      allowed_tools: checked
        ? [...value.allowed_tools.filter((tool) => tool !== name), name]
        : value.allowed_tools.filter((tool) => tool !== name),
    })
  }

  return (
    <div className="grid gap-4">
      <label className="grid gap-1 text-xs text-muted">
        Nombre
        <input
          autoComplete="off"
          className="rounded-[var(--radio-s)] border border-line bg-surface-raised px-3 py-2 text-sm text-text disabled:opacity-60"
          disabled={disabled}
          onChange={(event) => update({ name: event.target.value })}
          value={value.name}
        />
      </label>

      <label className="grid gap-1 text-xs text-muted">
        Descripción
        <textarea
          className="min-h-16 resize-y rounded-[var(--radio-s)] border border-line bg-surface-raised px-3 py-2 text-sm text-text disabled:opacity-60"
          disabled={disabled}
          onChange={(event) => update({ description: event.target.value })}
          value={value.description}
        />
      </label>

      <label className="grid gap-1 text-xs text-muted">
        Especialidad
        <input
          autoComplete="off"
          className="rounded-[var(--radio-s)] border border-line bg-surface-raised px-3 py-2 text-sm text-text disabled:opacity-60"
          disabled={disabled}
          onChange={(event) => update({ specialty: event.target.value })}
          value={value.specialty}
        />
      </label>

      <label className="grid gap-1 text-xs text-muted">
        System prompt
        <textarea
          className="min-h-48 resize-y rounded-[var(--radio-s)] border border-line bg-pre-bg p-3 font-mono text-xs text-pre-text disabled:opacity-60"
          disabled={disabled}
          onChange={(event) => update({ system_prompt: event.target.value })}
          spellCheck={false}
          value={value.system_prompt}
        />
        <span className="text-[11px] leading-relaxed text-muted">
          Los prompts se guardan en inglés.
        </span>
      </label>

      <div className="grid gap-2">
        <span className="text-xs text-muted">Permisos de herramientas</span>
        <div className="flex flex-wrap gap-2">
          {PRESETS.map((preset) => (
            <button
              aria-pressed={activePreset === preset}
              className="rounded-[var(--radio-s)] border border-line px-2 py-1 text-xs text-muted transition-colors hover:bg-surface-hover hover:text-text aria-pressed:border-accent/40 aria-pressed:bg-accent/10 aria-pressed:text-accent disabled:cursor-not-allowed disabled:opacity-60"
              disabled={disabled}
              key={preset.label}
              onClick={() => update({ allowed_tools: preset.tools })}
              type="button"
            >
              {preset.label}
            </button>
          ))}
          {!activePreset && (
            <span className="rounded-[var(--radio-s)] border border-accent/40 bg-accent/10 px-2 py-1 text-xs text-accent">
              Personalizado
            </span>
          )}
        </div>
        <p className="text-[11px] leading-relaxed text-muted">
          Los permisos se aplican a las herramientas del subagente. Las herramientas marcadas
          requieren aprobación antes de ejecutarse.
        </p>
        <div className="grid max-h-60 content-start gap-2 overflow-y-auto pr-1">
          {subagentTools.length === 0 ? (
            <p className="text-xs text-muted">No hay herramientas disponibles para subagentes.</p>
          ) : (
            subagentTools.map((tool) => (
              <label
                className="flex items-start gap-2 rounded-[var(--radio-s)] border border-line bg-bg p-2"
                key={tool.name}
              >
                <input
                  checked={value.allowed_tools.includes(tool.name)}
                  className="mt-0.5 h-4 w-4 accent-[var(--accent)]"
                  disabled={disabled}
                  onChange={(event) => toggleTool(tool.name, event.target.checked)}
                  type="checkbox"
                />
                <span className="min-w-0">
                  <span className="block font-mono text-xs text-text">{tool.name}</span>
                  <span className="block text-[11px] leading-snug text-muted">
                    {tool.description}
                  </span>
                  {tool.requires_approval && (
                    <span className="block text-[11px] text-warn-2">Requiere aprobación.</span>
                  )}
                </span>
              </label>
            ))
          )}
        </div>
      </div>

      <label className="flex items-center gap-2 text-xs text-muted">
        <input
          checked={value.enabled}
          className="h-4 w-4 accent-[var(--accent)]"
          disabled={disabled}
          onChange={(event) => update({ enabled: event.target.checked })}
          type="checkbox"
        />
        Agente habilitado
      </label>
    </div>
  )
}
