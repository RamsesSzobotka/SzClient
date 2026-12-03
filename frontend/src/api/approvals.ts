import { apiRequest } from './client'

export type ApprovalKind = 'command' | 'delete_file' | 'agent'

export async function decideAuthorization(
  authorizationId: string,
  kind: ApprovalKind,
  approved: boolean,
): Promise<void> {
  const endpoint =
    kind === 'agent' ? 'agent-authorizations' : 'authorizations'
  await apiRequest(
    `/${endpoint}/${encodeURIComponent(authorizationId)}/decision`,
    {
      method: 'POST',
      body: JSON.stringify({ approved }),
    },
  )
}
