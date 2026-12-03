import { apiRequest } from './client'

export async function decideCommandAuthorization(
  authorizationId: string,
  approved: boolean,
): Promise<void> {
  await apiRequest(
    `/authorizations/${encodeURIComponent(authorizationId)}/decision`,
    {
      method: 'POST',
      body: JSON.stringify({ approved }),
    },
  )
}
