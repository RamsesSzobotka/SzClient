import { apiRequest } from './client'
import type { McpServerDefinition } from '../types/Mcp'

export async function listMcpServers(): Promise<McpServerDefinition[]> {
  const response = await apiRequest('/mcp/servers')
  return (await response.json()) as McpServerDefinition[]
}

export async function createMcpServer(
  name: string,
  server: Record<string, unknown>,
): Promise<McpServerDefinition> {
  const response = await apiRequest('/mcp/servers', {
    method: 'POST',
    body: JSON.stringify({ name, server }),
  })
  return (await response.json()) as McpServerDefinition
}

export async function updateMcpServer(
  name: string,
  server: Record<string, unknown>,
): Promise<McpServerDefinition> {
  const response = await apiRequest(`/mcp/servers/${encodeURIComponent(name)}`, {
    method: 'PUT',
    body: JSON.stringify({ server }),
  })
  return (await response.json()) as McpServerDefinition
}

export async function deleteMcpServer(name: string): Promise<void> {
  await apiRequest(`/mcp/servers/${encodeURIComponent(name)}`, { method: 'DELETE' })
}
