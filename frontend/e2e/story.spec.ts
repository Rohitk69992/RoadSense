import { test, expect } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
const sizes = [1920, 1440, 1280, 1024, 768, 390, 360, 320]
test('landing print controls, horizontal reading and keyboard workspace access', async ({
  page,
}) => {
  const failures: string[] = []
  page.on('pageerror', (e) => failures.push(e.name))
  page.on('request', (r) => {
    if (new URL(r.url()).pathname.startsWith('/api/') || new URL(r.url()).hostname !== '127.0.0.1')
      failures.push(r.resourceType())
  })
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.goto('/')
  await expect(page.locator('.surface')).toHaveAttribute('data-ready', 'true')
  await expect(page.locator('h1')).toContainText('Read the road.')
  await page.waitForTimeout(1150)
  await page.screenshot({ path: 'test-results/creative/hero.png' })
  const results = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'])
    .analyze()
  expect
    .soft(
      results.violations.map((v) => [
        v.id,
        v.nodes.slice(0, 3).map((n) => [n.target, n.failureSummary]),
      ]),
    )
    .toEqual([])
  await page.getByRole('button', { name: 'Next illustration' }).click()
  await expect(page.locator('.studies')).toContainText('Wireframe')
  await page.getByRole('button', { name: 'Previous illustration' }).click()
  await expect(page.locator('.studies')).toContainText('Terrain')
  await page.locator('.mast').getByText('How it works').click()
  await expect(page).toHaveURL(/#workflow$/)
  await expect(page.getByText('Choose a clip.')).toBeInViewport()
  const y = await page
    .locator('.workflow')
    .evaluate((el) => el.getBoundingClientRect().top + window.scrollY)
  for (const [i, title] of [
    'Choose a clip.',
    'Inspect the surface.',
    'Keep the context.',
  ].entries()) {
    await page.evaluate((top) => window.scrollTo({ top, behavior: 'instant' }), y + 900 * i)
    await expect(page.getByText(title)).toBeInViewport({ ratio: 0.95 })
    await page.waitForTimeout(180)
    await page.screenshot({ path: 'test-results/creative/step-' + i + '.png' })
  }
  await page.locator('.mapping').scrollIntoViewIfNeeded()
  await expect(page.locator('.sphere canvas')).toHaveAttribute('data-ready', 'true')
  await page.locator('.mast').getByText('Open workspace').press('Enter')
  await expect(page).toHaveURL(/\/workspace$/)
  await expect(page.getByText('Open video analysis')).toBeVisible()
  await expect(page.locator('canvas')).toHaveCount(0)
  await expect(page.locator('main')).toBeFocused()
  expect(failures).toEqual([])
})

test('responsive landing, native mobile reading and working menu', async ({ page }) => {
  await page.goto('/')
  await expect(page.locator('.surface')).toHaveAttribute('data-ready', 'true')
  for (const width of sizes) {
    await page.setViewportSize({ width, height: width > 900 ? 960 : 840 })
    await page.waitForTimeout(160)
    expect
      .soft(await page.evaluate(() => document.documentElement.scrollWidth), String(width))
      .toBeLessThanOrEqual(width)
    const edges = await page
      .locator('.mast .brand,.mast .launch,.lead h1,.lead .btn')
      .evaluateAll((nodes) =>
        nodes
          .map((n) => n.getBoundingClientRect())
          .every((r) => r.left >= 0 && r.right <= innerWidth),
      )
    expect.soft(edges, String(width)).toBe(true)
    if (width <= 768) await expect(page.locator('.track')).toHaveCSS('display', 'block')
    if (width === 390 || width === 768) {
      await page.waitForTimeout(1100)
      await page.screenshot({ path: 'test-results/creative/landing-' + width + '.png' })
    }
  }
  await page.getByRole('button', { name: 'Open menu' }).press('Enter')
  await page.getByRole('dialog').getByText('Mapping').click()
  await expect(page.getByRole('dialog')).not.toBeVisible()
  await expect(page).toHaveURL(/#mapping$/)
  await expect(page.locator('.mapping')).toBeInViewport()
  await page.locator('.lead .launch').click()
  await expect(page.getByText(/Local preview only/)).toBeVisible()
})
test('static narrative respects user preferences and absent canvas APIs', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.addInitScript(() =>
    Object.defineProperty(HTMLCanvasElement.prototype, 'getContext', { value: () => null }),
  )
  await page.goto('/')
  await expect(page.locator('.site')).toHaveAttribute('data-quality', 'reduced')
  await expect(page.locator('.track')).toHaveCSS('display', 'block')
  await expect(page.locator('.fallback svg')).toBeVisible()
  await expect(page.locator('.lead h1')).toHaveCSS('animation-name', 'none')
  await page.locator('.lead .launch').press('Enter')
  await page.getByRole('button', { name: 'Toggle dark mode' }).click()
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
  await page.getByRole('link', { name: 'Settings', exact: true }).click()
  await page.getByLabel('Reduce motion').check()
  await page.emulateMedia({ reducedMotion: 'no-preference' })
  await page.getByRole('link', { name: 'RoadSense home' }).click()
  await expect(page.locator('.site')).toHaveAttribute('data-quality', 'reduced')
  await expect(page.locator('.pin-stage')).toHaveCSS('position', 'static')
})
