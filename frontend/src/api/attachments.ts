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

export async function deleteAttachment(attachmentId: string): Promise<void> {
  await apiRequest(`/attachments/${encodeURIComponent(attachmentId)}`, { method: 'DELETE' })
}
