import { apiJson, apiRequest } from './client'

export interface AttachmentSummary {
  id: string
  filename: string
  mime_type: string
  size_bytes: number
}

export interface Attachment extends AttachmentSummary {
  created_at: string
}

export async function uploadAttachment(file: File): Promise<Attachment> {
  const body = new FormData()
  body.append('file', file, file.name)
  return apiJson<Attachment>('/attachments', { method: 'POST', body })
}

export async function deleteAttachment(
  attachmentId: string,
  force = false,
): Promise<void> {
  const query = force ? '?force=true' : ''
  await apiRequest(`/attachments/${encodeURIComponent(attachmentId)}${query}`, {
    method: 'DELETE',
  })
}

export async function listAttachments(): Promise<Attachment[]> {
  return apiJson<Attachment[]>('/attachments')
}

export async function reuseAttachment(attachmentId: string): Promise<Attachment> {
  return apiJson<Attachment>(
    `/attachments/${encodeURIComponent(attachmentId)}/reuse`,
    { method: 'POST' },
  )
}

export async function deleteAllAttachments(): Promise<void> {
  await apiRequest('/attachments', { method: 'DELETE' })
}

export async function fetchAttachmentBlob(attachmentId: string): Promise<Blob> {
  const response = await apiRequest(`/attachments/${encodeURIComponent(attachmentId)}`)
  return response.blob()
}
