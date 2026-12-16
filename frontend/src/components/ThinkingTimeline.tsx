import { useMemo, type ReactNode } from 'react'

export interface TimelineTool {
  id: string
  name: string
  status: string
  thinkingOffset?: number
}

export function ToolIcon({
  className = 'h-3 w-3 shrink-0 text-muted',
}: {
  className?: string
}) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      fill="none"
      stroke="currentColor"
      strokeLinecap="round"
      strokeLinejoin="round"
      strokeWidth="2"
      viewBox="0 0 24 24"
    >
      <path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z" />
    </svg>
  )
}

export function ToolRow({ tool }: { tool: TimelineTool }) {
  return (
    <div className="flex items-center gap-1.5 rounded-[var(--radio-s)] border border-line bg-bg px-2 py-1">
      <ToolIcon />
      <span className="min-w-0 flex-1 truncate font-mono text-[11px] text-text">
        {tool.name}
      </span>
      {tool.status === 'running' && (
        <span
          aria-label="Herramienta en ejecución"
          className="h-2.5 w-2.5 shrink-0 animate-pulse rounded-[2px] bg-warn"
          role="status"
        />
      )}
      {tool.status === 'background' && (
        <span
          aria-label="Herramienta en segundo plano"
          className="h-2.5 w-2.5 shrink-0 animate-pulse rounded-[2px] bg-info"
          role="status"
        />
      )}
    </div>
  )
}

export default function ThinkingTimeline({
  thinking,
  tools,
  renderTool,
}: {
  thinking: string
  tools: TimelineTool[]
  renderTool?: (tool: TimelineTool) => ReactNode
}) {
  const parts = useMemo(() => {
    const positioned = tools
      .filter((tool) => tool.thinkingOffset !== undefined)
      .sort((a, b) => (a.thinkingOffset ?? 0) - (b.thinkingOffset ?? 0))
    const items: Array<{ key: string; text?: string; tool?: TimelineTool }> = []
    let cursor = 0

    positioned.forEach((tool, index) => {
      const offset = Math.min(Math.max(tool.thinkingOffset ?? 0, 0), thinking.length)
      const text = thinking.slice(cursor, offset)
      if (text) items.push({ key: `text-${index}`, text })
      items.push({ key: tool.id, tool })
      cursor = offset
    })

    const rest = thinking.slice(cursor)
    if (rest) items.push({ key: 'text-rest', text: rest })
    for (const tool of tools) {
      if (tool.thinkingOffset === undefined) items.push({ key: tool.id, tool })
    }
    return items
  }, [thinking, tools])

  return (
    <div className="grid gap-1">
      {parts.map((part) =>
        part.tool ? (
          <div key={part.key}>
            {renderTool ? renderTool(part.tool) : <ToolRow tool={part.tool} />}
          </div>
        ) : (
          <div className="whitespace-pre-wrap" key={part.key}>
            {part.text}
          </div>
        ),
      )}
    </div>
  )
}
