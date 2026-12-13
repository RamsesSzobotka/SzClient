import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import ThinkingTimeline from './ThinkingTimeline'

describe('ThinkingTimeline', () => {
  it('muestra el pensamiento cuando no hay herramientas', () => {
    render(<ThinkingTimeline thinking="Pensando paso a paso" tools={[]} />)

    expect(screen.getByText('Pensando paso a paso')).toBeInTheDocument()
  })

  it('intercala el texto con las herramientas según su desplazamiento', () => {
    render(
      <ThinkingTimeline
        thinking="abcdef"
        tools={[{ id: 't1', name: 'leer_archivo', status: 'completed', thinkingOffset: 3 }]}
      />,
    )

    expect(screen.getByText('abc')).toBeInTheDocument()
    expect(screen.getByText('leer_archivo')).toBeInTheDocument()
    expect(screen.getByText('def')).toBeInTheDocument()
  })

  it('marca como cargando una herramienta en ejecución', () => {
    render(
      <ThinkingTimeline
        thinking=""
        tools={[{ id: 't1', name: 'leer_archivo', status: 'running' }]}
      />,
    )

    expect(
      screen.getByRole('status', { name: 'Herramienta en ejecución' }),
    ).toBeInTheDocument()
  })

  it('usa renderTool cuando se provee', () => {
    render(
      <ThinkingTimeline
        thinking=""
        renderTool={(tool) => <span>fila personalizada: {tool.name}</span>}
        tools={[{ id: 't1', name: 'x', status: 'running' }]}
      />,
    )

    expect(screen.getByText('fila personalizada: x')).toBeInTheDocument()
  })
})
