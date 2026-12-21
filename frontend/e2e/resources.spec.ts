import { readFile } from 'node:fs/promises'
import { test, expect, type Page } from '@playwright/test'
const stamp = () => ({ version: 1, asOf: new Date().toISOString() })
const health = () => ({
  ...stamp(),
  status: 'online',
  processingRef: null,
  capabilities: { video: false, notifications: false, acknowledgement: false },
})
const empty = () => ({ ...stamp(), events: [], alerts: [], trips: [] })
async function configure(page: Page) {
  await page.goto('/settings')
  await page.getByLabel('FastAPI origin').fill(new URL(page.url()).origin)
  await page.getByText('Connect to API').click()
  await expect(page.getByText('Disconnect API')).toBeVisible()
}
test('loading, genuinely empty and unavailable records remain distinct', async ({ page }) => {
  let release!: () => void
  const gate = new Promise<void>((resolve) => {
    release = resolve
  })
  await page.route('**/api/v1/health', (route) => route.fulfill({ json: health() }))
  await page.route('**/api/v1/overview', async (route) => {
    await gate
    await route.fulfill({ json: { ...empty(), trips: null } })
  })
  await configure(page)
  await page.getByRole('link', { name: 'Command Center' }).click()
  await expect(page.getByText('Loading…').first()).toBeVisible()
  release()
  await expect(page.getByText('No recorded hazards.')).toBeVisible()
  await expect(page.getByText('Records unavailable')).toBeVisible()
  await expect(page.getByText('No recorded trips.')).toHaveCount(0)
  await expect(page.locator('.health').getByText('Unavailable', { exact: true })).toBeVisible()
  await page.getByRole('link', { name: 'Alert Center' }).click()
  await expect(page.getByText('No matching notifications.')).toBeVisible()
})
test('unavailable, failed, invalid and stale responses never produce records', async ({ page }) => {
  let step = 0
  await page.route('**/api/v1/health', (route) => route.fulfill({ status: 503 }))
  await page.route('**/api/v1/overview', (route) =>
    step === 0
      ? route.fulfill({ status: 500 })
      : route.fulfill({
          json:
            step === 1
              ? { ...empty(), events: [{ id: 'invalid' }] }
              : { ...empty(), asOf: new Date(0).toISOString() },
        }),
  )
  await configure(page)
  await expect(page.getByRole('alert')).toContainText('Service unavailable')
  await expect(page.locator('dd').filter({ hasText: 'Unable to retrieve valid data' })).toHaveCount(
    1,
  )
  for (step = 1; step <= 2; step++) {
    const response = page.waitForResponse('**/api/v1/overview')
    await page.getByText('Refresh status').click()
    await response
    await expect(
      page
        .locator('dd')
        .filter({ hasText: step === 1 ? 'Unable to retrieve valid data' : 'Data out of date' }),
    ).toHaveCount(1)
  }
  await page.getByRole('link', { name: 'Trip History' }).click()
  await expect(page.getByText('Data out of date')).toBeVisible()
  await expect(page.getByText('Export JSON')).toHaveCount(0)
})
test('connected client rejects internal fields and never reads an engineering endpoint', async ({
  page,
}) => {
  const paths = new Set<string>()
  await page.route(
    (url) => url.pathname.startsWith('/api/'),
    (route) => {
      const path = new URL(route.request().url()).pathname
      paths.add(path)
      return route.fulfill({
        json: path.endsWith('health')
          ? { ...health(), detector: { model: { id: 'internal-test', version: 'test' } } }
          : {
              ...empty(),
              events: [
                {
                  verified: true,
                  createdAt: stamp().asOf,
                  id: 'review',
                  source: 'review',
                  sourceId: 'test',
                  experimentId: 'internal-test',
                },
              ],
            },
      })
    },
  )
  await configure(page)
  await expect(page.locator('dd').filter({ hasText: 'Unable to retrieve valid data' })).toHaveCount(
    2,
  )
  await page.getByRole('link', { name: 'Command Center' }).click()
  await expect(
    page.locator('.empty').filter({ hasText: 'Unable to retrieve valid data' }).first(),
  ).toBeVisible()
  await expect(page.locator('body')).not.toContainText(
    /internal-test|experiment|registry|model analytics/i,
  )
  expect([...paths].sort()).toEqual(['/api/v1/health', '/api/v1/overview'])
})
test('missing geolocation, event association, notifications, trip search and export', async ({
  page,
}) => {
  const record = { createdAt: stamp().asOf, verified: true, sourceId: 'test-only' }
  const event = { ...record, id: 'review', source: 'review', tripId: 'trip' }
  const located = {
    ...event,
    id: 'located',
    gps: { lat: 1, lng: 2, verified: true, source: 'metadata', accuracyMeters: 5 },
  }
  let tileRequests = 0
  await page.route('https://tile.openstreetmap.org/**', (r) => {
    tileRequests++
    return r.abort()
  })
  await page.route('**/api/v1/health', (r) => r.fulfill({ json: health() }))
  await page.route('**/api/v1/overview', (r) =>
    r.fulfill({
      json: {
        ...empty(),
        events: [event, located],
        trips: [{ ...record, id: 'trip', source: 'import', events: [event] }],
      },
    }),
  )
  await configure(page)
  await page.getByRole('link', { name: 'Hazard Map' }).click()
  await expect(page.getByText('Select a hazard to inspect its details.')).toBeVisible()
  await page.getByText(/No verified GPS/).click()
  await expect(page.getByText('Distance unavailable')).toBeVisible()
  await expect(page.getByText('GPS unavailable')).toBeVisible()
  await expect(page.getByText('Confidence unavailable')).toBeVisible()
  expect(tileRequests).toBe(0)
  await page.getByText('Load map').click()
  await expect(page.locator('.pin')).toHaveCount(1)
  await expect(page.getByText('Map tiles unavailable')).toBeVisible()
  await page.getByRole('link', { name: 'Alert Center' }).click()
  await expect(page.getByText('No matching notifications.')).toBeVisible()
  await expect(page.locator('.notice')).toHaveCount(0)
  await page.getByRole('link', { name: 'Trip History' }).click()
  await page.getByRole('searchbox').fill('Model Analytics')
  await expect(page.getByText('No matching sessions.')).toBeVisible()
  await expect(page.locator('a[href*="analytics"],a[href*="owner"]')).toHaveCount(0)
  await page.getByRole('searchbox').fill('trip')
  await expect(page.getByText('Duration unavailable').first()).toBeVisible()
  await page.getByLabel('Filter trips').selectOption('Without hazards')
  await expect(page.getByText('No matching sessions.')).toBeVisible()
  await page.getByLabel('Filter trips').selectOption('With hazards')
  const download = page.waitForEvent('download')
  await page.getByText('Export JSON').click()
  const file = await download
  expect(file.suggestedFilename()).toContain('api-trip')
  const raw = await readFile(await file.path(), 'utf8')
  expect(JSON.parse(raw).data.events).toEqual([event])
  expect(raw).not.toMatch(/model|experiment|registry|dataset|checkpoint/i)
})

test('only verified notifications create unread indicators and an unconfirmed change cannot succeed', async ({
  page,
}) => {
  let ack = false
  const evidence = { sourceId: 'test-only', createdAt: stamp().asOf, verified: true }
  await page.route('**/api/v1/**', (route) => {
    const request = route.request()
    const path = new URL(request.url()).pathname
    if (path.endsWith('/health'))
      return route.fulfill({
        json: {
          ...health(),
          capabilities: { video: false, notifications: true, acknowledgement: true },
        },
      })
    if (path.endsWith('/overview'))
      return route.fulfill({
        json: {
          ...empty(),
          alerts: [
            {
              ...evidence,
              id: 'notice',
              source: 'notification',
              acknowledged: ack,
              channel: 'in-app',
              event: { ...evidence, id: 'hazard', source: 'review' },
            },
          ],
        },
      })
    if (path.endsWith('/alerts/notice/ack')) {
      ack = true
      return route.fulfill({ status: 204 })
    }
    if (path.endsWith('/settings/notifications')) return route.fulfill({ status: 204 })
    return route.fulfill({
      json: { ...stamp(), notifications: { emailConfigured: false, buzzer: false } },
    })
  })
  await configure(page)
  await page.getByRole('link', { name: 'Alert Center' }).click()
  await expect(page.locator('.bell .notice')).toBeVisible()
  await expect(page.locator('.notification')).toHaveCount(1)
  await page.getByLabel('Severity').selectOption('High')
  await expect(page.getByText('No matching notifications.')).toBeVisible()
  await page.getByLabel('Severity').selectOption('All')
  await expect(page.getByText(/Delivery unknown/)).toBeVisible()
  await page.getByRole('button', { name: 'Acknowledge', exact: true }).click()
  await expect(page.getByText('Acknowledged', { exact: true })).toBeVisible()
  await expect(page.locator('.notice')).toHaveCount(0)
  await page.getByLabel('External buzzer').check()
  await page.getByText('Apply preferences').click()
  await expect(page.getByText('Configuration could not be confirmed.')).toBeVisible()
})
