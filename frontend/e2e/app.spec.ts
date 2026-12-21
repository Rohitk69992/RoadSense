import { test, expect, type Page } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
const production = process.env.PREVIEW === '1'
const routes = [
  'Command Center',
  'Live Drive',
  'Video Analysis',
  'Hazard Map',
  'Trip History',
  'Model Analytics',
  'Alert Center',
  'Settings',
]
const errors: string[] = []
test.beforeEach(async ({ page }) => {
  errors.length = 0
  page.on('pageerror', (e) => errors.push(e.message))
})
test.afterEach(() => {
  expect(errors).toEqual([])
})
async function goto(page: Page, path = '/') {
  await page.goto(path)
  await expect(page.locator('main h2, main .stage, main .geo, main .empty').first()).toBeVisible()
  await expect(page.getByText('This view couldn’t load.', { exact: false })).toHaveCount(0)
}
test('production fails closed', async ({ page }) => {
  test.skip(!production)
  await goto(page)
  await expect(page.getByRole('alert')).toContainText('Backend unavailable')
  await expect(page.getByText('Simulation', { exact: true })).toHaveCount(0)
  await expect(page.getByText('MG Road')).toHaveCount(0)
  await goto(page, '/drive')
  await expect(page.getByText(/Local preview only/)).toBeVisible()
})
test.describe('development', () => {
  test.skip(production)
  test('dashboard review', async ({ page }) => {
    await page.setViewportSize({ width: 1366, height: 860 })
    await goto(page)
    await expect(page.getByText('MG Road').first()).toBeVisible()
    await page.waitForTimeout(2500)
    await page.screenshot({ path: 'test-results/home.png' })
    await page.setViewportSize({ width: 390, height: 844 })
    await page.waitForTimeout(500)
    await page.screenshot({ path: 'test-results/mobile.png', fullPage: true })
  })
  test('navigation, responsive bounds and accessibility', async ({ page }) => {
    await goto(page)
    for (const title of routes) {
      await page.setViewportSize({ width: 1280, height: 800 })
      await page.getByRole('navigation').getByRole('link', { name: title, exact: true }).click()
      await expect(page.locator('h1')).toHaveText(title)
      await expect(page.locator('main h2, main .stage, main .geo').first()).toBeVisible()
      await page.waitForTimeout(450)
      await page.screenshot({ path: 'test-results/' + title + '.png' })
      const results = await new AxeBuilder({ page })
        .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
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
      for (const width of [820, 360, 320]) {
        await page.setViewportSize({ width, height: 760 })
        await page.waitForTimeout(120)
        expect
          .soft(await page.evaluate(() => document.documentElement.scrollWidth), title)
          .toBeLessThanOrEqual(width)
      }
    }
  })
})
