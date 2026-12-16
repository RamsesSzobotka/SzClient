export interface LiveToolActivity {
  runId: string
  toolCallId: string
  name: string
  status: string
  arguments?: string
  result?: unknown
  thinkingOffset?: number
}

export type LiveToolActivityMap = Record<string, LiveToolActivity[]>

export function upsertLiveTool(
  current: LiveToolActivityMap,
  activity: LiveToolActivity,
): LiveToolActivityMap {
  const list = current[activity.runId] ?? []
  const index = list.findIndex((item) => item.toolCallId === activity.toolCallId)

  if (index === -1) {
    return { ...current, [activity.runId]: [...list, activity] }
  }

  const existing = list[index]
  const next = [...list]
  next[index] = {
    ...existing,
    ...activity,
    ...(activity.arguments === undefined ? { arguments: existing.arguments } : {}),
  }
  return { ...current, [activity.runId]: next }
}
