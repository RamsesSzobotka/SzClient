import type { McpServerSummary, ToolSummary } from '../api/agents'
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

const TOOL_COPY: Record<string, { label: string; hint: string }> = {
  list_files: { label: 'Ver archivos', hint: 'Ver qué archivos hay en el workspace.' },
  read_file: { label: 'Leer archivos', hint: 'Abrir y leer el contenido de un archivo.' },
  write_file: { label: 'Crear archivos', hint: 'Escribir archivos nuevos.' },
  edit_file: { label: 'Modificar archivos', hint: 'Cambiar el contenido de archivos existentes.' },
  delete_file: { label: 'Borrar archivos', hint: 'Eliminar archivos del workspace.' },
  create_directory: { label: 'Crear carpetas', hint: 'Crear carpetas nuevas en el workspace.' },
  search_files: { label: 'Buscar archivos', hint: 'Encontrar archivos por nombre o patrón.' },
  search_in_files: {
    label: 'Buscar en los archivos',
    hint: 'Buscar texto dentro del contenido de los archivos.',
  },
  search_documents: {
    label: 'Buscar en lo indexado',
    hint: 'Buscar dentro del contenido ya indexado del workspace.',
  },
  list_agents: { label: 'Ver otros agentes', hint: 'Consultar qué agentes existen.' },
  get_agent: {
    label: 'Consultar un agente',
    hint: 'Leer qué hace otro agente y qué puede usar.',
  },
  list_executions: {
    label: 'Ver ejecuciones',
    hint: 'Consultar las ejecuciones de otros agentes en el chat.',
  },
  get_execution_result: {
    label: 'Leer un resultado',
    hint: 'Ver el resultado de una ejecución de otro agente.',
  },
  run_command: {
    label: 'Ejecutar comandos',
    hint: 'Correr comandos del sistema dentro del workspace.',
  },
}

function matchesPreset(selected: string[], preset: string[]): boolean {
  return (
    selected.length === preset.length && preset.every((tool) => selected.includes(tool))
  )
}

export default function AgentConfigForm({
  value,
  onChange,
  tools,
  mcpServers = [],
  disabled = false,
}: {
  value: AgentConfigValue
  onChange: (next: AgentConfigValue) => void
  tools: ToolSummary[]
  mcpServers?: McpServerSummary[]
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

  function toggleMcp(name: string, checked: boolean) {
    update({
      allowed_mcp: checked
        ? [...value.allowed_mcp.filter((server) => server !== name), name]
        : value.allowed_mcp.filter((server) => server !== name),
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
        <span className="text-xs text-muted">Qué podrá hacer</span>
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
          Elige qué puede usar el subagente. Las acciones marcadas pedirán tu aprobación antes de
          ejecutarse.
        </p>
        <div className="grid max-h-60 content-start gap-2 overflow-y-auto pr-1">
          {subagentTools.length === 0 ? (
            <p className="text-xs text-muted">No hay acciones disponibles para subagentes.</p>
          ) : (
            subagentTools.map((tool) => {
              const copy = TOOL_COPY[tool.name] ?? {
                label: tool.name,
                hint: tool.description,
              }
              return (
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
                    <span className="block text-xs font-medium text-text">{copy.label}</span>
                    <span className="block text-[11px] leading-snug text-muted">{copy.hint}</span>
                    {tool.requires_approval && (
                      <span className="block text-[11px] text-warn-2">Requiere aprobación.</span>
                    )}
                  </span>
                </label>
              )
            })
          )}
        </div>
      </div>

      <div className="grid gap-2">
        <span className="text-xs text-muted">Herramientas MCP</span>
        <p className="text-[11px] leading-relaxed text-muted">
          Habilita los servidores MCP cuyas herramientas podrá usar este subagente.
        </p>
        {mcpServers.length === 0 ? (
          <p className="text-xs text-muted">
            No hay servidores MCP configurados.
          </p>
        ) : (
          <div className="grid max-h-48 content-start gap-2 overflow-y-auto pr-1">
            {mcpServers.map((server) => (
              <label
                className="flex items-start gap-2 rounded-[var(--radio-s)] border border-line bg-bg p-2"
                key={server.name}
              >
                <input
                  checked={value.allowed_mcp.includes(server.name)}
                  className="mt-0.5 h-4 w-4 accent-[var(--accent)]"
                  disabled={disabled}
                  onChange={(event) => toggleMcp(server.name, event.target.checked)}
                  type="checkbox"
                />
                <span className="min-w-0">
                  <span className="block text-xs font-medium text-text">{server.name}</span>
                  <span className="block text-[11px] leading-snug text-muted">
                    {server.type === 'local' ? 'Local · stdio' : 'Remoto · HTTP'}
                    {server.disabled ? ' · Deshabilitado' : ''}
                  </span>
                </span>
              </label>
            ))}
          </div>
        )}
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
