import type { AgentCreatePayload, AgentType } from '../api/agents'

export interface AgentConfigValue {
  name: string
  description: string
  specialty: string
  system_prompt: string
  allowed_tools: string[]
  allowed_mcp: string[]
  enabled: boolean
}

export interface AgentConfigPatch {
  name?: string
  description?: string
  specialty?: string | null
  system_prompt?: string
  allowed_tools?: string[]
  allowed_mcp?: string[]
  enabled?: boolean
}

interface AgentConfigSource {
  name: string
  description: string
  specialty: string | null
  system_prompt: string
  allowed_tools: string[]
  allowed_mcp: string[]
  enabled: boolean
}

export const EMPTY_AGENT_CONFIG: AgentConfigValue = {
  name: '',
  description: '',
  specialty: '',
  system_prompt: '',
  allowed_tools: [],
  allowed_mcp: [],
  enabled: true,
}

export function agentConfigFrom(agent: AgentConfigSource): AgentConfigValue {
  return {
    name: agent.name,
    description: agent.description,
    specialty: agent.specialty ?? '',
    system_prompt: agent.system_prompt,
    allowed_tools: agent.allowed_tools,
    allowed_mcp: agent.allowed_mcp,
    enabled: agent.enabled,
  }
}

export function mergeAgentConfig(
  base: AgentConfigValue,
  patch: AgentConfigPatch,
): AgentConfigValue {
  return {
    name: patch.name ?? base.name,
    description: patch.description ?? base.description,
    specialty: patch.specialty === undefined ? base.specialty : patch.specialty ?? '',
    system_prompt: patch.system_prompt ?? base.system_prompt,
    allowed_tools: patch.allowed_tools ?? base.allowed_tools,
    allowed_mcp: patch.allowed_mcp ?? base.allowed_mcp,
    enabled: patch.enabled ?? base.enabled,
  }
}

export function agentConfigToPayload(
  value: AgentConfigValue,
  agentType: AgentType = 'specialized',
): AgentCreatePayload {
  return {
    name: value.name.trim(),
    description: value.description.trim(),
    specialty: value.specialty.trim() || null,
    system_prompt: value.system_prompt.trim(),
    allowed_tools: value.allowed_tools,
    allowed_mcp: value.allowed_mcp,
    enabled: value.enabled,
    agent_type: agentType,
  }
}
