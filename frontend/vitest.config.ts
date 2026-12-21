import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  envDir: false,
  publicDir: false,
  test: { environment: 'jsdom', include: ['tests/**/*.test.ts?(x)'] },
})
