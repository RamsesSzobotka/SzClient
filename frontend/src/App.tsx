import { useCallback, useEffect, useRef, useState } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'

import McpSettings from './features/mcp/McpSettings'
import AppShell from './layouts/AppShell'

function RoutePlaceholder({ title, description }: { title: string; description: string }) {
  return (
    <main className="grid min-h-full content-center justify-items-center gap-3 px-6 text-center">
      <h2 className="font-serif text-[clamp(24px,3vw,32px)] font-medium">{title}</h2>
      <p className="max-w-[440px] text-sm leading-relaxed text-muted">{description}</p>
    </main>
  )
}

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
      <Routes>
        <Route element={<AppShell onOpenSettings={() => setSettingsOpen(true)} />}>
          <Route index element={<Navigate replace to="/chat" />} />
          <Route
            element={
              <RoutePlaceholder
                description="Aquí aparecerá la conversación con tu asistente."
                title="Chat"
              />
            }
            path="/chat"
          />
          <Route
            element={
              <RoutePlaceholder
                description="Abre un espacio de trabajo para explorar y trabajar con sus archivos."
                title="Espacios de trabajo"
              />
            }
            path="/workspaces"
          />
          <Route
            element={
              <RoutePlaceholder
                description="Administra y configura los agentes de tu equipo."
                title="Agentes"
              />
            }
            path="/agents"
          />
          <Route
            element={
              <RoutePlaceholder
                description="Consulta los modelos disponibles para tus conversaciones."
                title="Modelos"
              />
            }
            path="/models"
          />
          <Route path="*" element={<Navigate replace to="/chat" />} />
        </Route>
      </Routes>
      {settingsOpen && <SettingsModal onClose={closeSettings} />}
    </>
  )
}

export default App
