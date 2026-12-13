# Tests del frontend

Runner: **Vitest 5** con `jsdom` y Testing Library (`@testing-library/react`,
`@testing-library/user-event`, `@testing-library/jest-dom`).

## Decisión

Un único runner para todo el frontend. Los tres tests existentes usaban `node:test` y no los
ejecutaba ningún script; se migraron a Vitest y se eliminó `node:test`. Vitest reutiliza la
configuración de Vite (React) y cubre tanto lógica pura como componentes, así que no se mantienen
dos runners en paralelo.

## Comandos

```bash
npm test          # ejecución única (vitest run)
npm run test:watch # modo vigilancia
```

La configuración vive en `vitest.config.ts`: entorno `jsdom`, setup en `src/test/setup.ts`
(jest-dom, limpieza tras cada test y polyfill de `<dialog>`) y `VITE_API_URL` definida para que
`lib/config.ts` no falle al importarse. Los tests nunca hacen red real.

## Convenciones

- Cada test vive junto al código que prueba: `*.test.ts` / `*.test.tsx`.
- Los módulos de `src/api/` se mockean con `vi.mock`; nada de backend ni `fetch` real.
- Se cubren los estados de carga, error y vacío donde el componente los tenga.
- Nunca se debilita ni se borra un test para ponerlo en verde.
