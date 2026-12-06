import type { AgentCreatePayload } from './agents'
import { apiRequest } from './client'

export type ApprovalKind = 'command' | 'delete_file' | 'agent'

export async function decideAuthorization(
  authorizationId: string,
  kind: ApprovalKind,
  approved: boolean,
  agent?: AgentCreatePayload,
): Promise<void> {
  const endpoint =
    kind === 'agent' ? 'agent-authorizations' : 'authorizations'
  const body: Record<string, unknown> = { approved }
  if (agent) body.agent = agent
  await apiRequest(
    `/${endpoint}/${encodeURIComponent(authorizationId)}/decision`,
    {
      method: 'POST',
      body: JSON.stringify(body),
    },
  )
}
