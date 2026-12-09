import assert from 'node:assert/strict'
import test from 'node:test'

import { isNearBottom } from './scroll.ts'

test('exactamente en el fondo cuenta como cerca del fondo', () => {
  assert.equal(isNearBottom({ scrollTop: 900, scrollHeight: 1200, clientHeight: 300 }), true)
})

test('dentro del umbral cuenta como cerca del fondo', () => {
  assert.equal(isNearBottom({ scrollTop: 850, scrollHeight: 1200, clientHeight: 300 }), true)
})

test('fuera del umbral no cuenta como cerca del fondo', () => {
  assert.equal(isNearBottom({ scrollTop: 800, scrollHeight: 1200, clientHeight: 300 }), false)
})

test('contenido más corto que el contenedor está en el fondo', () => {
  assert.equal(isNearBottom({ scrollTop: 0, scrollHeight: 200, clientHeight: 400 }), true)
  assert.equal(isNearBottom({ scrollTop: 0, scrollHeight: 0, clientHeight: 0 }), true)
})
