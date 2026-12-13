import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    include: ['src/**/*.test.{ts,tsx}'],
    clearMocks: true,
    // `config.ts` exige la URL en cada import; los tests nunca hacen red real.
    env: { VITE_API_URL: 'http://127.0.0.1:8000' },
  },
})
