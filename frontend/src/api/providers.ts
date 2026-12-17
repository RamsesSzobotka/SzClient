import { apiJson } from './client'

export type CloudProviderType = 'opencode_zen' | 'nvidia' | 'ollama_cloud'

export interface Provider {
  id: string
  name: string
  provider_type: string
  base_url: string | null
  enabled: boolean
  shared: boolean
  has_api_key: boolean
  status: 'ready' | 'incomplete' | 'disabled'
  warning: string | null
}

export async function listProviders(): Promise<Provider[]> {
  return apiJson<Provider[]>('/providers')
}

export async function connectProvider(
  providerType: CloudProviderType,
  apiKey: string,
): Promise<Provider> {
  return apiJson<Provider>('/providers', {
    method: 'POST',
    body: JSON.stringify({ provider_type: providerType, api_key: apiKey }),
  })
}
