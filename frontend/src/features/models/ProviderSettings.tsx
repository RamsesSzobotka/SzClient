import { useCallback, useEffect, useState, type FormEvent } from 'react'

import {
  connectProvider,
  listProviders,
  type CloudProviderType,
  type Provider,
} from '../../api/providers'
import { listModels, type ProviderModel } from '../../api/models'

const cloudProviders: {
  type: CloudProviderType
  name: string
  description: string
}[] = [
  {
    type: 'opencode_zen',
    name: 'OpenCode Zen',
    description: 'Conecta tu cuenta de OpenCode Zen para cargar sus modelos.',
  },
  {
    type: 'nvidia',
    name: 'NVIDIA',
    description: 'Conecta NVIDIA para cargar los modelos disponibles en tu cuenta.',
  },
  {
    type: 'ollama_cloud',
    name: 'Ollama Cloud',
    description:
      'Conecta Ollama Cloud con tu API key para cargar los modelos en la nube.',
  },
]

function getErrorMessage(error: unknown): string {
  return error instanceof Error
    ? error.message
    : 'Ocurrió un error inesperado. Inténtalo de nuevo.'
}

function ProviderSettings() {
  const [providers, setProviders] = useState<Provider[]>([])
  const [models, setModels] = useState<ProviderModel[]>([])
  const [providersLoading, setProvidersLoading] = useState(true)
  const [modelsLoading, setModelsLoading] = useState(true)
  const [providersError, setProvidersError] = useState<string | null>(null)
  const [modelsError, setModelsError] = useState<string | null>(null)
  const [expandedProvider, setExpandedProvider] =
    useState<CloudProviderType | null>(null)
  const [apiKeys, setApiKeys] = useState<Record<CloudProviderType, string>>({
    opencode_zen: '',
    nvidia: '',
    ollama_cloud: '',
  })
  const [submittingProvider, setSubmittingProvider] =
    useState<CloudProviderType | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)

  const refreshProviders = useCallback(async () => {
    try {
      setProviders(await listProviders())
      setProvidersError(null)
    } catch (error) {
      setProvidersError(getErrorMessage(error))
    } finally {
      setProvidersLoading(false)
    }
  }, [])

  const refreshModels = useCallback(async () => {
    try {
      setModels(await listModels())
      setModelsError(null)
    } catch (error) {
      setModelsError(getErrorMessage(error))
    } finally {
      setModelsLoading(false)
    }
  }, [])

  useEffect(() => {
    let active = true
    void listProviders()
      .then((loadedProviders) => {
        if (!active) return
        setProviders(loadedProviders)
        setProvidersError(null)
      })
      .catch((error: unknown) => {
        if (active) setProvidersError(getErrorMessage(error))
      })
      .finally(() => {
        if (active) setProvidersLoading(false)
      })
    void listModels()
      .then((loadedModels) => {
        if (!active) return
        setModels(loadedModels)
        setModelsError(null)
      })
      .catch((error: unknown) => {
        if (active) setModelsError(getErrorMessage(error))
      })
      .finally(() => {
        if (active) setModelsLoading(false)
      })

    return () => {
      active = false
    }
  }, [])

  async function handleConnect(
    event: FormEvent<HTMLFormElement>,
    providerType: CloudProviderType,
  ) {
    event.preventDefault()
    setSubmittingProvider(providerType)
    setActionError(null)
    try {
      const provider = await connectProvider(providerType, apiKeys[providerType])
      setProviders((current) => [
        ...current.filter((item) => item.provider_type !== providerType),
        provider,
      ])
      setApiKeys((current) => ({ ...current, [providerType]: '' }))
      setModelsLoading(true)
      await refreshModels()
    } catch (error) {
      setActionError(getErrorMessage(error))
    } finally {
      setSubmittingProvider(null)
    }
  }

  return (
    <section aria-labelledby="providers-title" className="grid content-start gap-4">
      <div>
        <h3 className="text-sm font-semibold" id="providers-title">
          Modelos y proveedores
        </h3>
        <p className="mt-2 text-sm leading-relaxed text-muted">
          Conecta un proveedor con su API key. La URL se configura automáticamente y la
          credencial se guarda cifrada en el backend.
        </p>
      </div>

      {providersLoading ? (
        <p className="text-sm text-muted" role="status">Cargando proveedores…</p>
      ) : providersError ? (
        <div className="grid gap-2 rounded-[var(--radio)] border border-line bg-bg p-4">
          <p className="text-sm text-danger">{providersError}</p>
          <button
            aria-label="Reintentar"
            className="grid h-7 w-7 place-items-center rounded-[var(--radio-s)] text-accent transition-colors hover:bg-surface-hover hover:text-text"
            onClick={() => {
              setProvidersLoading(true)
              void refreshProviders()
            }}
            title="Reintentar"
            type="button"
          >
            <RefreshIcon />
          </button>
        </div>
      ) : (
        <div className="grid gap-2">
          {cloudProviders.map((option) => {
            const provider = providers.find(
              (item) => item.provider_type === option.type,
            )
            const expanded = expandedProvider === option.type
            const providerModels = provider
              ? models.filter((model) => model.provider_id === provider.id)
              : []

            return (
              <section
                className="overflow-hidden rounded-[var(--radio)] border border-line bg-bg"
                key={option.type}
              >
                <button
                  aria-expanded={expanded}
                  className="flex min-h-12 w-full items-center justify-between gap-3 px-4 py-3 text-left hover:bg-surface-hover"
                  onClick={() =>
                    setExpandedProvider(expanded ? null : option.type)
                  }
                  type="button"
                >
                  <span className="min-w-0">
                    <span className="block text-sm font-medium text-text">
                      {provider?.name ?? option.name}
                    </span>
                    <span className="mt-1 block text-xs text-muted">
                      {provider ? 'Conectado' : 'Conectar proveedor'}
                    </span>
                  </span>
                  <svg
                    aria-hidden="true"
                    className={`h-4 w-4 shrink-0 text-muted transition-transform ${expanded ? 'rotate-180' : ''}`}
                    fill="none"
                    stroke="currentColor"
                    viewBox="0 0 24 24"
                  >
                    <path
                      d="m6 9 6 6 6-6"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      strokeWidth="2"
                    />
                  </svg>
                </button>

                {expanded && (
                  <div className="grid gap-3 border-t border-line p-4">
                    {provider ? (
                      <>
                        <p className="text-xs text-muted">{option.description}</p>
                        {provider.warning && (
                          <p className="text-xs text-danger">{provider.warning}</p>
                        )}
                        {modelsLoading ? (
                          <p className="text-xs text-muted" role="status">
                            Cargando modelos…
                          </p>
                        ) : modelsError ? (
                          <div className="grid gap-2">
                            <p className="text-xs text-danger">{modelsError}</p>
                            <button
                              aria-label="Reintentar"
                              className="grid h-7 w-7 place-items-center rounded-[var(--radio-s)] text-accent transition-colors hover:bg-surface-hover hover:text-text"
                              onClick={() => {
                                setModelsLoading(true)
                                void refreshModels()
                              }}
                              title="Reintentar"
                              type="button"
                            >
                              <RefreshIcon />
                            </button>
                          </div>
                        ) : providerModels.length > 0 ? (
                          <ul className="grid gap-1" aria-label={`Modelos de ${provider.name}`}>
                            {providerModels.map((model) => (
                              <li
                                className="rounded-[var(--radio-s)] bg-surface px-3 py-2 font-mono text-xs text-text"
                                key={model.id}
                              >
                                {model.model}
                              </li>
                            ))}
                          </ul>
                        ) : (
                          <p className="text-xs text-muted">
                            No hay modelos disponibles para este proveedor.
                          </p>
                        )}
                      </>
                    ) : (
                      <form
                        className="grid gap-3"
                        onSubmit={(event) => void handleConnect(event, option.type)}
                      >
                        <p className="text-xs leading-relaxed text-muted">
                          {option.description}
                        </p>
                        <label className="grid gap-2 text-xs font-medium text-text">
                          API key
                          <input
                            autoComplete="off"
                            className="h-9 rounded-[var(--radio-s)] border border-line bg-surface px-3 text-sm text-text outline-none focus:border-accent"
                            name={`${option.type}-api-key`}
                            onChange={(event) =>
                              setApiKeys((current) => ({
                                ...current,
                                [option.type]: event.target.value,
                              }))
                            }
                            placeholder="Pega tu API key"
                            required
                            type="password"
                            value={apiKeys[option.type]}
                          />
                        </label>
                        {actionError && (
                          <p className="text-xs text-danger" role="alert">
                            {actionError}
                          </p>
                        )}
                        <button
                          className="w-fit rounded-[var(--radio-s)] bg-accent px-3 py-2 text-xs font-semibold text-send-text disabled:opacity-50"
                          disabled={
                            submittingProvider !== null ||
                            !apiKeys[option.type].trim()
                          }
                          type="submit"
                        >
                          {submittingProvider === option.type
                            ? 'Conectando…'
                            : 'Conectar'}
                        </button>
                      </form>
                    )}
                  </div>
                )}
              </section>
            )
          })}
        </div>
      )}
    </section>
  )
}

function RefreshIcon({ className = 'h-4 w-4' }: { className?: string }) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      fill="none"
      stroke="currentColor"
      strokeLinecap="round"
      strokeLinejoin="round"
      strokeWidth="1.8"
      viewBox="0 0 24 24"
    >
      <path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8" />
      <path d="M21 3v5h-5" />
      <path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16" />
      <path d="M3 21v-5h5" />
    </svg>
  )
}

export default ProviderSettings
