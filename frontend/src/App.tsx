import { useCallback, useEffect, useRef, useState } from 'react'

import McpSettings from './features/mcp/McpSettings'

function SettingsModal({ onClose }: { onClose: () => void }) {
  const [activeSection, setActiveSection] = useState<'general' | 'mcp'>('general')
  const closeButton = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    const opener = document.activeElement
    closeButton.current?.focus()

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') onClose()
    }

    window.addEventListener('keydown', handleKeyDown)
    return () => {
      window.removeEventListener('keydown', handleKeyDown)
      if (opener instanceof HTMLElement) opener.focus()
    }
  }, [onClose])

  return (
    <div
      className="fixed inset-0 z-10 grid place-items-center bg-black/70 p-6"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose()
      }}
    >
      <section
        aria-labelledby="settings-title"
        aria-modal="true"
        className="grid max-h-[85vh] w-full max-w-4xl grid-rows-[auto_1fr] overflow-hidden rounded-[var(--radio-modal)] border border-line bg-surface shadow-2xl"
        role="dialog"
      >
        <header className="flex items-center justify-between border-b border-line px-5 py-4">
          <h2 className="font-serif text-2xl" id="settings-title">
            Configuración
          </h2>
          <button
            aria-label="Cerrar configuración"
            className="rounded border border-line px-3 py-2 text-xs hover:bg-surface-hover"
            onClick={onClose}
            ref={closeButton}
            type="button"
          >
            Cerrar
          </button>
        </header>
        <div className="grid min-h-0 md:grid-cols-[178px_1fr]">
          <nav
            aria-label="Secciones de configuración"
            className="flex gap-2 overflow-auto border-b border-line p-3 md:flex-col md:border-b-0 md:border-r"
          >
            <button
              aria-current={activeSection === 'general' ? 'page' : undefined}
              className="rounded px-3 py-2 text-left text-sm text-muted hover:bg-surface-hover aria-[current=page]:bg-surface-raised aria-[current=page]:text-accent"
              onClick={() => setActiveSection('general')}
              type="button"
            >
              General
            </button>
            <button
              aria-current={activeSection === 'mcp' ? 'page' : undefined}
              className="rounded px-3 py-2 text-left text-sm text-muted hover:bg-surface-hover aria-[current=page]:bg-surface-raised aria-[current=page]:text-accent"
              onClick={() => setActiveSection('mcp')}
              type="button"
            >
              MCP
            </button>
          </nav>
          <div className="min-h-0 overflow-auto p-5">
            {activeSection === 'mcp' ? (
              <McpSettings />
            ) : (
              <section className="grid gap-4">
                <h3 className="text-sm font-semibold">General</h3>
                <p className="text-sm text-muted">Tema oscuro e idioma español.</p>
              </section>
            )}
          </div>
        </div>
      </section>
    </div>
  )
}

function App() {
  const [settingsOpen, setSettingsOpen] = useState(false)
  const closeSettings = useCallback(() => setSettingsOpen(false), [])

  return (
    <>
      <main className="grid min-h-screen place-content-center gap-3 text-center">
        <h1 className="font-serif text-2xl tracking-[-.02em]">
          <span className="text-accent">✦</span> SzClient
        </h1>
        <p className="text-sm text-muted">Entorno listo.</p>
        <button
          className="mx-auto mt-2 rounded border border-line bg-surface px-4 py-2 text-sm hover:bg-surface-hover"
          onClick={() => setSettingsOpen(true)}
          type="button"
        >
          Configuración
        </button>
      </main>
      {settingsOpen && <SettingsModal onClose={closeSettings} />}
    </>
  )
}

export default App
