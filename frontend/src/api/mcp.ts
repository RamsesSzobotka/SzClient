import { apiJson, apiRequest } from './client'
import type { McpServerDefinition, McpServerTestResult } from '../types/Mcp'

export async function listMcpServers(): Promise<McpServerDefinition[]> {
  return apiJson<McpServerDefinition[]>('/mcp/servers')
}

export async function createMcpServer(
  name: string,
  server: Record<string, unknown>,
): Promise<McpServerDefinition> {
  return apiJson<McpServerDefinition>('/mcp/servers', {
    method: 'POST',
    body: JSON.stringify({ name, server }),
  })
}

export async function updateMcpServer(
  name: string,
  server: Record<string, unknown>,
): Promise<McpServerDefinition> {
  return apiJson<McpServerDefinition>(`/mcp/servers/${encodeURIComponent(name)}`, {
    method: 'PUT',
    body: JSON.stringify({ server }),
  })
}

export async function deleteMcpServer(name: string): Promise<void> {
  await apiRequest(`/mcp/servers/${encodeURIComponent(name)}`, { method: 'DELETE' })
}

export async function testMcpServer(
  name: string,
  server: Record<string, unknown>,
): Promise<McpServerTestResult> {
  return apiJson<McpServerTestResult>('/mcp/servers/test', {
    method: 'POST',
    body: JSON.stringify({ name, server }),
  })
}
