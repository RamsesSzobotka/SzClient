import { apiJson } from './client'

export type AgentType = 'main' | 'specialized'

export interface AgentSummary {
  id: string
  name: string
  description: string
  specialty: string | null
  agent_type: AgentType
  allowed_tools: string[]
  allowed_mcp: string[]
  enabled: boolean
  created_at: string
  updated_at: string
}

export interface AgentDetail extends AgentSummary {
  system_prompt: string
}

export interface AgentCreatePayload {
  name: string
  description: string
  specialty: string | null
  system_prompt: string
  allowed_tools: string[]
  allowed_mcp: string[]
  enabled: boolean
  agent_type: AgentType
}

export interface ToolSummary {
  name: string
  description: string
  requires_approval: boolean
  available_to_subagents: boolean
}

export interface AgentPermissionEntry {
  agent_id: string
  name: string
  description: string
  agent_type: AgentType
  enabled: boolean
  allowed_tools: string[]
  allowed_mcp: string[]
}

export interface McpServerSummary {
  name: string
  type: 'local' | 'remote'
  disabled: boolean
}

export interface AgentPermissionsResponse {
  agents: AgentPermissionEntry[]
  tools: ToolSummary[]
  mcp_servers: McpServerSummary[]
}

export async function listAgents(): Promise<AgentSummary[]> {
  return apiJson<AgentSummary[]>('/agents')
}

export async function getAgent(id: string): Promise<AgentDetail> {
  return apiJson<AgentDetail>(`/agents/${encodeURIComponent(id)}`)
}

export async function createAgent(payload: AgentCreatePayload): Promise<AgentDetail> {
  return apiJson<AgentDetail>('/agents', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export async function updateAgent(
  id: string,
  payload: Partial<AgentCreatePayload>,
): Promise<AgentDetail> {
  return apiJson<AgentDetail>(`/agents/${encodeURIComponent(id)}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export async function proposeAgent(
  description: string,
  model: string,
): Promise<AgentCreatePayload> {
  return apiJson<AgentCreatePayload>('/agents/proposals', {
    method: 'POST',
    body: JSON.stringify({ description, model }),
  })
}

export async function listAgentPermissions(): Promise<AgentPermissionsResponse> {
  return apiJson<AgentPermissionsResponse>('/agent-permissions')
}
