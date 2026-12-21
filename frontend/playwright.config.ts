import { defineConfig } from '@playwright/test'
const production = process.env.PREVIEW === '1'
const baseURL = 'http://127.0.0.1:' + (production ? 4182 : 5182)
export default defineConfig({
  testDir: 'e2e',
  grep: production ? /production fails closed/ : undefined,
  grepInvert: production ? undefined : /production fails closed/,
  outputDir: production ? 'test-results/production' : 'test-results/dev',
  workers: 1,
  fullyParallel: false,
  timeout: 60000,
  expect: { timeout: 12000 },
  use: {
    actionTimeout: 10000,
    baseURL,
    launchOptions: {
      args: ['--disable-gpu', '--disable-background-networking', '--renderer-process-limit=2'],
    },
  },
  webServer: {
    command:
      'npm run ' +
      (production ? 'preview' : 'dev') +
      ' -- --host 127.0.0.1 --strictPort --port ' +
      (production ? 4182 : 5182),
    url: baseURL,
    timeout: 60000,
  },
})
