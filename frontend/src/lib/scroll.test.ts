import { describe, expect, it } from 'vitest'

import { isNearBottom } from './scroll.ts'

describe('isNearBottom', () => {
  it('exactamente en el fondo cuenta como cerca del fondo', () => {
    expect(isNearBottom({ scrollTop: 900, scrollHeight: 1200, clientHeight: 300 })).toBe(true)
  })

  it('dentro del umbral cuenta como cerca del fondo', () => {
    expect(isNearBottom({ scrollTop: 850, scrollHeight: 1200, clientHeight: 300 })).toBe(true)
  })

  it('fuera del umbral no cuenta como cerca del fondo', () => {
    expect(isNearBottom({ scrollTop: 800, scrollHeight: 1200, clientHeight: 300 })).toBe(false)
  })

  it('contenido más corto que el contenedor está en el fondo', () => {
    expect(isNearBottom({ scrollTop: 0, scrollHeight: 200, clientHeight: 400 })).toBe(true)
    expect(isNearBottom({ scrollTop: 0, scrollHeight: 0, clientHeight: 0 })).toBe(true)
  })
})
