import { useState } from 'react'

import { useSession } from '../../hooks/useSession'

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : 'Ocurrió un error inesperado.'
}

export default function LoginPage() {
  const { login, register } = useSession()
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [identifier, setIdentifier] = useState('')
  const [username, setUsername] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  function switchMode(nextMode: 'login' | 'register') {
    setMode(nextMode)
    setError('')
  }

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      if (mode === 'login') {
        await login(identifier.trim(), password)
      } else {
        await register(username.trim(), email.trim(), password)
      }
    } catch (submitError) {
      setError(errorMessage(submitError))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <main className="grid h-full place-items-center overflow-auto bg-bg px-6 py-10">
      <section className="w-full max-w-[380px] rounded-[var(--radio)] border border-line bg-surface p-6 shadow-2xl">
        <div aria-label="SzAI" role="img" className="flex items-center gap-2 font-serif text-[19px] tracking-[-.02em]">
          <img src="/LogoSz.png" alt="SzAI" className="h-[19px] w-auto" />
          <span>SzAI</span>
        </div>

        <h1 className="mt-5 font-serif text-2xl font-medium">
          {mode === 'login' ? 'Inicia sesión' : 'Crea una cuenta'}
        </h1>
        <p className="mt-2 text-sm leading-relaxed text-muted">
          {mode === 'login'
            ? 'Accede con tu usuario o correo para continuar.'
            : 'Registra un usuario para empezar a usar SzClient.'}
        </p>

        <form className="mt-5 grid gap-3" onSubmit={handleSubmit}>
          {mode === 'login' ? (
            <label className="grid gap-1 text-xs text-muted">
              Usuario o correo
              <input
                autoComplete="username"
                autoFocus
                className="h-10 rounded-[var(--radio-s)] border border-line bg-bg px-3 text-sm text-text placeholder:text-placeholder focus:border-accent/50 focus:outline-none focus:ring-4 focus:ring-accent/5"
                onChange={(event) => setIdentifier(event.target.value)}
                placeholder="nombre o correo@ejemplo.com"
                required
                value={identifier}
              />
            </label>
          ) : (
            <>
              <label className="grid gap-1 text-xs text-muted">
                Usuario
                <input
                  autoComplete="username"
                  autoFocus
                  className="h-10 rounded-[var(--radio-s)] border border-line bg-bg px-3 text-sm text-text placeholder:text-placeholder focus:border-accent/50 focus:outline-none focus:ring-4 focus:ring-accent/5"
                  minLength={3}
                  onChange={(event) => setUsername(event.target.value)}
                  placeholder="tu usuario"
                  required
                  value={username}
                />
              </label>
              <label className="grid gap-1 text-xs text-muted">
                Correo electrónico
                <input
                  autoComplete="email"
                  className="h-10 rounded-[var(--radio-s)] border border-line bg-bg px-3 text-sm text-text placeholder:text-placeholder focus:border-accent/50 focus:outline-none focus:ring-4 focus:ring-accent/5"
                  onChange={(event) => setEmail(event.target.value)}
                  placeholder="correo@ejemplo.com"
                  required
                  type="email"
                  value={email}
                />
              </label>
            </>
          )}

          <label className="grid gap-1 text-xs text-muted">
            Contraseña
            <input
              autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
              className="h-10 rounded-[var(--radio-s)] border border-line bg-bg px-3 text-sm text-text placeholder:text-placeholder focus:border-accent/50 focus:outline-none focus:ring-4 focus:ring-accent/5"
              minLength={mode === 'register' ? 8 : undefined}
              onChange={(event) => setPassword(event.target.value)}
              placeholder="••••••••"
              required
              type="password"
              value={password}
            />
          </label>
          {mode === 'register' && (
            <p className="text-[11px] text-muted">La contraseña debe tener al menos 8 caracteres.</p>
          )}

          {error && (
            <p
              className="rounded-[var(--radio-s)] border border-danger/40 bg-toast-error-bg px-3 py-2 text-sm text-toast-error-text"
              role="alert"
            >
              {error}
            </p>
          )}

          <button
            className="h-10 rounded-[var(--radio-s)] bg-accent text-sm font-semibold text-send-text transition-colors hover:bg-send-hover disabled:opacity-60"
            disabled={submitting}
            type="submit"
          >
            {submitting
              ? mode === 'login'
                ? 'Iniciando sesión…'
                : 'Creando cuenta…'
              : mode === 'login'
                ? 'Iniciar sesión'
                : 'Crear cuenta'}
          </button>
        </form>

        <p className="mt-4 text-center text-xs text-muted">
          {mode === 'login' ? '¿No tienes cuenta?' : '¿Ya tienes cuenta?'}{' '}
          <button
            className="text-accent hover:text-accent-strong"
            onClick={() => switchMode(mode === 'login' ? 'register' : 'login')}
            type="button"
          >
            {mode === 'login' ? 'Regístrate' : 'Inicia sesión'}
          </button>
        </p>
      </section>
    </main>
  )
}
