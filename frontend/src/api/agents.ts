import { apiJson } from './client'

export interface AgentSummary {
  id: string
  name: string
  description: string
  specialty: string | null
  agent_type: 'main' | 'specialized'
  enabled: boolean
}

export interface ToolSummary {
  name: string
  description: string
  requires_approval: boolean
  available_to_subagents: boolean
}

export async function listAgents(): Promise<AgentSummary[]> {
  return apiJson<AgentSummary[]>('/agents')
}

export async function listTools(): Promise<ToolSummary[]> {
  const permissions = await apiJson<{ tools: ToolSummary[] }>('/agent-permissions')
  return permissions.tools
}
