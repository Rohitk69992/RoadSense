import { test, expect } from '@playwright/test'
test('keyboard navigation, isolated device check and local preferences', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 })
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.addInitScript(() => {
    Object.defineProperty(navigator, 'geolocation', {
      value: {
        getCurrentPosition: (_: unknown, failure: (e: { code: number }) => void) =>
          failure({ code: 1 }),
      },
    })
  })
  await page.goto('/video')
  await page.getByLabel('Open menu').press('Enter')
  await page.getByRole('link', { name: 'Settings' }).press('Enter')
  await page.getByText('Check device location').click()
  await expect(page.getByText('Location permission denied')).toBeVisible()
  await page.getByLabel('Dark mode', { exact: true }).check()
  await page.getByLabel('Larger text').check()
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
  await expect(page.getByText('Notification configuration unavailable')).toBeVisible()
  await expect(page.locator('input[type=email]')).toHaveCount(0)
  await page.getByLabel('FastAPI origin').fill('https://example.org/path')
  await page.getByText('Connect to API').click()
  await expect(page.getByRole('alert')).toContainText('Enter an origin')
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375)
})
