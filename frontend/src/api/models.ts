import { apiJson } from './client'

export interface ProviderModel {
  id: string
  provider_id: string
  provider_type: 'local' | 'cloud'
  model: string
  provider_name: string | null
  context_length: number | null
  num_ctx: number | null
  capabilities: string[]
}

export async function listModels(): Promise<ProviderModel[]> {
  return apiJson<ProviderModel[]>('/models')
}
