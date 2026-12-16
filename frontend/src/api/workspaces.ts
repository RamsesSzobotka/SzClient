import { apiJson, apiRequest } from './client'

export interface Workspace {
  id: string
  name: string
  description: string | null
  path: string
  available: boolean
  created_at: string
  updated_at: string
  last_opened_at: string | null
}

export interface WorkspaceChange {
  id: number
  workspace_id: string
  chat_id: string | null
  path: string
  action: string
  diff: string | null
  created_at: string
}

export interface WorkspaceBrowseEntry {
  name: string
  path: string
}

export interface WorkspaceBrowse {
  path: string
  parent: string | null
  roots: WorkspaceBrowseEntry[]
  directories: WorkspaceBrowseEntry[]
}

export async function listWorkspaces(): Promise<Workspace[]> {
  return apiJson<Workspace[]>('/workspaces')
}

export async function createWorkspace(
  name: string,
  path: string,
  options: { description?: string | null; createMissing?: boolean } = {},
): Promise<Workspace> {
  return apiJson<Workspace>('/workspaces', {
    method: 'POST',
    body: JSON.stringify({
      name,
      path,
      ...(options.description !== undefined ? { description: options.description } : {}),
      ...(options.createMissing ? { create_missing: true } : {}),
    }),
  })
}

export async function reconnectWorkspace(id: string, path: string): Promise<Workspace> {
  return apiJson<Workspace>(`/workspaces/${encodeURIComponent(id)}/reconnect`, {
    method: 'POST',
    body: JSON.stringify({ path }),
  })
}

export async function deleteWorkspace(id: string): Promise<void> {
  await apiRequest(`/workspaces/${encodeURIComponent(id)}`, { method: 'DELETE' })
}

export async function revealWorkspace(id: string): Promise<void> {
  await apiRequest(`/workspaces/${encodeURIComponent(id)}/reveal`, { method: 'POST' })
}

export async function listWorkspaceChanges(
  id: string,
  chatId: string | null,
  limit = 100,
): Promise<WorkspaceChange[]> {
  const params = new URLSearchParams({ limit: String(limit) })
  if (chatId !== null) params.set('chat_id', chatId)
  return apiJson<WorkspaceChange[]>(
    `/workspaces/${encodeURIComponent(id)}/changes?${params.toString()}`,
  )
}

export async function revertWorkspaceChange(
  id: string,
  chatId: string,
  path?: string,
): Promise<void> {
  await apiRequest(`/workspaces/${encodeURIComponent(id)}/changes/revert`, {
    method: 'POST',
    body: JSON.stringify({ chat_id: chatId, ...(path !== undefined ? { path } : {}) }),
  })
}

export async function keepWorkspaceChanges(id: string, chatId: string): Promise<void> {
  await apiRequest(`/workspaces/${encodeURIComponent(id)}/changes/keep`, {
    method: 'POST',
    body: JSON.stringify({ chat_id: chatId }),
  })
}

export async function browseDirectories(path?: string): Promise<WorkspaceBrowse> {
  const query = path ? `?${new URLSearchParams({ path }).toString()}` : ''
  return apiJson<WorkspaceBrowse>(`/workspaces/browse${query}`)
}
