import { test, expect } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
const routes = [
  'Command Center',
  'Live Detection',
  'Video Analysis',
  'Hazard Map',
  'Trip History',
  'Alert Center',
  'Settings',
]
const errors: string[] = []
test.beforeEach(async ({ page }) => {
  errors.length = 0
  page.on('pageerror', (e) => errors.push(e.name))
  page.on('console', (msg) => {
    if (msg.type() === 'error') errors.push('console error')
  })
  page.on('response', (r) => {
    if (r.status() >= 400) errors.push(String(r.status()))
  })
  page.on('requestfailed', (r) =>
    errors.push(new URL(r.url()).pathname + ' ' + r.failure()?.errorText),
  )
  page.on('request', (r) => {
    const url = new URL(r.url())
    if (
      url.pathname.startsWith('/api/') ||
      url.hostname === 'tile.openstreetmap.org' ||
      ['fetch', 'xhr'].includes(r.resourceType())
    )
      errors.push('unexpected data request ' + url.pathname)
  })
})
test.afterEach(() => expect(errors).toEqual([]))

test('clean startup and removed route do not load any provider', async ({ page }) => {
  await page.goto('/drive')
  await expect(page).toHaveURL(/\/workspace$/)
  await expect(page.getByRole('heading', { name: 'Command Center' })).toBeVisible()
  await expect(page.getByText('Backend not configured').first()).toBeVisible()
  await expect(page.locator('.event,.trip,.notice,.pin,.geo,a[href="/drive"]')).toHaveCount(0)
  await expect(page.locator('body')).not.toContainText(
    /simulat|live drive|system online|MG Road|Bengaluru/i,
  )
  await expect(page.getByText('Open video analysis')).toBeVisible()
  await page.waitForLoadState('networkidle')
  const stores = await page.evaluate(async () => [
    localStorage.length,
    sessionStorage.length,
    (await indexedDB.databases()).length,
    (await caches.keys()).length,
    (await navigator.serviceWorker.getRegistrations()).length,
  ])
  expect(stores).toEqual([0, 0, 0, 0, 0])
  await page.evaluate(() => {
    localStorage.setItem(
      'roadsense.test.legacy',
      JSON.stringify({ source: 'simulation', location: 'Legacy test street' }),
    )
    localStorage.setItem('unrelated.preference', 'preserve')
    sessionStorage.setItem('user.note', 'keep')
  })
  await page.reload()
  await expect(page.getByText('Open video analysis')).toBeVisible()
  await expect(page.locator('body')).not.toContainText('Legacy test street')
  expect(
    await page.evaluate(() => [
      localStorage.getItem('unrelated.preference'),
      sessionStorage.getItem('user.note'),
      localStorage.length,
    ]),
  ).toEqual(['preserve', 'keep', 2])
  await page.getByText('Open video analysis').click()
  await expect(page.getByText(/Local preview only/)).toBeVisible()
})
test('retired routes and browser role claims cannot reveal owner navigation', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('role', 'owner'))
  for (const url of [
    '/analytics',
    '/analytics?role=owner',
    '/analytics/registry',
    '/model-analytics',
  ]) {
    await page.goto(url)
    await expect(page).toHaveURL(/\/workspace$/)
    await expect(page.locator('h1')).toHaveText('Command Center')
    await expect(page.getByText('Open video analysis')).toBeVisible()
    await expect(
      page.locator('a[href*="analytics"],a[href*="owner"],a[href*="drive"]'),
    ).toHaveCount(0)
  }
  const links = page.getByRole('navigation').getByRole('link')
  await expect(links).toHaveText(routes)
  await page.setViewportSize({ width: 360, height: 760 })
  await page.getByRole('button', { name: 'Open menu' }).click()
  await expect(links).toHaveText(routes)
  await page.getByRole('dialog').getByRole('link', { name: 'Settings' }).click()
  await expect(page.locator('h1')).toHaveText('Settings')
  await expect(page.getByLabel('FastAPI origin')).toBeVisible()
})

test('source and retired assets never serve engineering content', async ({ request }) => {
  for (const path of [
    '/owner',
    '/owner/model-analytics',
    '/owner/model-analytics/Analytics.tsx?raw',
    '/owner/model-analytics/registry.ts',
    '/owner/model-analytics/models.ts',
    '/src/features/Analytics.tsx',
    '/src/domain/models.ts',
    '/registry.ts',
    '/assets/Analytics-oEW4tARv.js',
    '/reports/local_training/09_EXPERIMENT_REGISTRY.csv',
    '/api/v1/models',
    '/test-results/Model%20Analytics.png',
    '/tests/integrity.test.ts?raw',
    '/scripts/audit-public.mjs',
    '/registry.json',
  ]) {
    const response = await request.get(path)
    if ([403, 404].includes(response.status())) continue
    expect(response.headers()['content-type'], path).toContain('text/html')
    const body = await response.text()
    expect(body, path).toContain('<div id="root">')
    expect(body, path).not.toMatch(/registry|experiment|recharts|YOLO|Analytics/i)
  }
})
test('navigation, responsive bounds and accessibility', async ({ page }) => {
  test.setTimeout(130000)
  await page.goto('/workspace')
  for (const title of routes) {
    await page.setViewportSize({ width: 1280, height: 800 })
    await page.getByRole('navigation').getByRole('link', { name: title, exact: true }).click()
    await expect(page.locator('h1')).toHaveText(title)
    await expect(page.locator('main h2').first()).toBeVisible()
    await expect(page.locator('main')).not.toContainText(
      /simulat|live drive|MG Road|Bengaluru|this view couldn/i,
    )
    await expect(page.locator('.notice,.event,.pin,.trip,.box')).toHaveCount(0)
    await expect(page.locator('body')).not.toContainText(
      /model analytics|experiment|registry|YOLO|deployment|repository snapshot/i,
    )
    await page.waitForTimeout(300)
    await page.screenshot({ path: 'test-results/' + title + '.png' })
    const results = await new AxeBuilder({ page })
      .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'])
      .analyze()
    expect
      .soft(
        results.violations.map((v) => [
          v.id,
          v.nodes.slice(0, 2).map((n) => [n.target, n.failureSummary]),
        ]),
        title,
      )
      .toEqual([])
    for (const width of [1920, 1440, 1280, 1024, 820, 768, 390, 360, 320]) {
      await page.setViewportSize({ width, height: 760 })
      await page.waitForTimeout(120)
      expect
        .soft(await page.evaluate(() => document.documentElement.scrollWidth), title)
        .toBeLessThanOrEqual(width)
      if (width === 390 || width === 1024)
        await page.screenshot({
          path: 'test-results/creative/' + title + '-' + width + '.png',
          fullPage: true,
        })
      if (width === 360 && title === 'Command Center')
        await page.screenshot({ path: 'test-results/mobile.png', fullPage: true })
    }
  }
})
