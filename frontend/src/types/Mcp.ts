// TODO: tipos escritos a mano. Pendiente generarlos desde /openapi.json con
// openapi-typescript (docs/architecture.md); no editar a mano cuando exista el generador.

export interface McpTimeout {
  startup?: number
  catalog?: number
  execution?: number
}

export interface McpLocalServer {
  type: 'local'
  command: string[]
  cwd?: string
  environment?: Record<string, string>
  disabled?: boolean
  timeout?: McpTimeout
}

export interface McpRemoteServer {
  type: 'remote'
  url: string
  headers?: Record<string, string>
  disabled?: boolean
  timeout?: McpTimeout
}

export type McpServerConfig = McpLocalServer | McpRemoteServer

export type McpServerStatus = 'connected' | 'connecting' | 'disabled' | 'error'

export interface McpServerTool {
  name: string
  description: string
}

export interface McpServerDefinition {
  name: string
  server: McpServerConfig
  status: McpServerStatus
  error: string | null
  tools: McpServerTool[]
}

export interface McpServerTestResult {
  ok: boolean
  error: string | null
  tools: string[]
}
