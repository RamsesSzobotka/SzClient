import { useState } from 'react'

export default function ChatPage() {
  const [modelPickerOpen, setModelPickerOpen] = useState(false)

  return (
    <main className="flex min-h-full flex-col px-[var(--pad-panel)]">
      <section className="flex min-h-0 flex-1 flex-col items-center justify-center gap-3 px-6 text-center">
        <h2 className="font-serif text-[clamp(24px,3vw,32px)] font-medium">
          ¿En qué puedo ayudarte?
        </h2>
        <p className="max-w-[440px] text-sm leading-relaxed text-muted">
          Esta conversación comienza sin proyecto. Puedes asociarlo cuando el selector esté disponible.
        </p>
      </section>

      <section className="relative mx-auto mb-6 w-full max-w-[var(--ancho-composer)]">
        <div
          aria-label="Modelos disponibles"
          className="absolute bottom-full left-0 z-10 mb-2 w-60 rounded-[var(--radio-s)] border border-line bg-surface-raised p-3 text-xs text-muted shadow-xl"
          hidden={!modelPickerOpen}
          id="model-picker"
          role="status"
        >
          Los modelos disponibles aparecerán aquí.
        </div>
        <div className="grid gap-2 rounded-[var(--radio-composer)] border border-line bg-surface p-3 shadow-[0_14px_35px_rgba(0,0,0,.2)] transition-colors focus-within:border-accent/50 focus-within:ring-4 focus-within:ring-accent/5">
          <textarea
            aria-label="Escribe tu mensaje"
            className="min-h-[32px] max-h-[200px] resize-y border-0 bg-transparent px-1 py-1 text-sm text-text outline-none placeholder:text-placeholder"
            placeholder="Escribe tu mensaje…"
            rows={1}
          />
          <div className="flex items-center justify-between gap-3 border-t border-line pt-2">
            <button
              aria-controls="model-picker"
              aria-expanded={modelPickerOpen}
              className="flex h-8 items-center gap-2 rounded-[var(--radio-s)] px-2 text-xs text-muted transition-colors hover:text-text"
              onClick={() => setModelPickerOpen((open) => !open)}
              type="button"
            >
              Seleccionar modelo
              <svg aria-hidden="true" className="h-3.5 w-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path d="m7 10 5 5 5-5" strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" />
              </svg>
            </button>
            <div className="flex items-center gap-3">
              <span className="font-mono text-[11px] text-muted">— (—)</span>
              <button
                aria-label="Enviar mensaje"
                className="grid h-9 w-9 place-items-center rounded-[var(--radio-s)] bg-accent text-send-text transition-colors hover:bg-send-hover disabled:cursor-not-allowed disabled:opacity-50"
                disabled
                type="button"
              >
                <svg aria-hidden="true" className="h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path d="m5 12 14-7-4 14-3-6-7-1Z" strokeLinejoin="round" strokeWidth="1.8" />
                  <path d="m12 13 7-8" strokeLinecap="round" strokeWidth="1.8" />
                </svg>
              </button>
            </div>
          </div>
        </div>
      </section>
    </main>
  )
}
