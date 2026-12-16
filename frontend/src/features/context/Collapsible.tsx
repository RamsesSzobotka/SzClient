import { useState, type ReactNode } from 'react'

interface CollapsibleProps {
  id: string
  title: string
  icon?: ReactNode
  defaultOpen?: boolean
  trailing?: ReactNode
  children: ReactNode
}

export default function Collapsible({
  id,
  title,
  icon,
  defaultOpen = false,
  trailing,
  children,
}: CollapsibleProps) {
  const [open, setOpen] = useState(defaultOpen)
  const contentId = `collapsible-${id}`

  return (
    <section>
      <h3 className="text-[10px] font-bold uppercase tracking-[.12em] text-muted">
        <button
          aria-controls={contentId}
          aria-expanded={open}
          className="flex w-full items-center justify-between gap-2 text-left transition-colors hover:text-text"
          onClick={() => setOpen((value) => !value)}
          type="button"
        >
          <span className="flex min-w-0 items-center gap-1.5">
            {icon}
            <span className="truncate">{title}</span>
          </span>
          <span className="flex shrink-0 items-center gap-1.5">
            {trailing}
            <span aria-hidden="true">{open ? '▼' : '▶'}</span>
          </span>
        </button>
      </h3>
      {open && (
        <div className="mt-3" id={contentId}>
          {children}
        </div>
      )}
    </section>
  )
}
