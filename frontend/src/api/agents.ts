import { apiJson } from './client'

export interface AgentSummary {
  id: string
  name: string
  description: string
  specialty: string | null
  agent_type: 'main' | 'specialized'
  enabled: boolean
}

export async function listAgents(): Promise<AgentSummary[]> {
  return apiJson<AgentSummary[]>('/agents')
}
