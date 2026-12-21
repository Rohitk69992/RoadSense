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
  await expect(page.locator('.scene')).toBeVisible()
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
  await page.getByRole('button', { name: 'Next 3D study' }).click()
  await expect(page.locator('.studies')).toContainText('Wireframe')
  await page.getByRole('button', { name: 'Next 3D study' }).click()
  await expect(page.locator('.studies')).toContainText('Point cloud')
  await page.getByRole('button', { name: 'Previous 3D study' }).click()
  await expect(page.locator('.studies')).toContainText('Wireframe')
  await page.locator('.mast').getByText('Pipeline').click()
  await expect(page).toHaveURL(/#pipeline$/)
  await expect(page.getByText('Camera acquisition')).toBeVisible()
  await page.locator('#technology').scrollIntoViewIfNeeded()
  await page.waitForTimeout(300)
  await page.screenshot({ path: 'test-results/creative/technology.png' })
  await page.getByRole('button', { name: 'Detection bounds' }).click()
  await expect(page.getByRole('button', { name: 'Detection bounds' })).toHaveAttribute('aria-pressed', 'true')
  await page.locator('.mapping').scrollIntoViewIfNeeded()
  await page.waitForTimeout(300)
  await page.screenshot({ path: 'test-results/creative/mapping.png' })
  await page.locator('.lead').getByRole('link', { name: /Command center/i }).click()
  await expect(page).toHaveURL(/\/workspace$/)
  await expect(page.locator('h1')).toHaveText('Command Center')
  await expect(page.locator('.video-entry')).toBeVisible()
  await expect(page.locator('canvas')).toHaveCount(0)
  await expect(page.locator('main')).toBeFocused()
  expect(failures).toEqual([])
})

test('responsive landing, native mobile reading and working menu', async ({ page }) => {
  await page.goto('/')
  await expect(page.locator('.scene')).toBeVisible()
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
      await page.waitForTimeout(700)
      await page.screenshot({ path: 'test-results/creative/landing-' + width + '.png' })
    }
  }
  await page.getByRole('button', { name: 'Open menu' }).press('Enter')
  await page.getByRole('dialog').getByText('Mapping').click()
  await expect(page.getByRole('dialog')).not.toBeVisible()
  await expect(page).toHaveURL(/#mapping$/)
  await expect(page.locator('.mapping')).toBeInViewport()
  await page.locator('.lead .launch').click()
  await expect(page).toHaveURL(/\/live$/)
  await expect(page.getByText(/Research prototype/i)).toBeVisible()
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
