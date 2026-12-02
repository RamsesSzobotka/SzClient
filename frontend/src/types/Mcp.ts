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

export interface McpServerDefinition {
  name: string
  server: McpServerConfig
}
