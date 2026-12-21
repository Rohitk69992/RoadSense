import { test, expect } from '@playwright/test'
test.skip(process.env.PREVIEW === '1')
test('mobile keyboard navigation, location denial and notification validation', async ({
  page,
}) => {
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
  await page.getByText('Check location permission').click()
  await expect(page.getByText('Location permission denied')).toBeVisible()
  await page.getByLabel('Dark mode', { exact: true }).check()
  await page.getByLabel('Larger text').check()
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
  await page.getByLabel('Email for hazard alerts').fill('test@example.com')
  await page.getByText('Validate settings').click()
  await expect(page.getByText('Configuration validated in simulation.')).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375)
  await page.screenshot({ path: 'test-results/preferences.png', fullPage: true })
})
test('degraded and empty API responses stay isolated from simulation', async ({ page }) => {
  await page.route('**/api/v1/overview', (route) =>
    route.fulfill({
      json: {
        version: 1,
        health: { status: 'degraded', detector: null, stream: false, location: false },
        trips: [],
        events: [],
        models: [],
        alerts: [],
      },
    }),
  )
  await page.goto('/alerts')
  await page.getByRole('button', { name: 'Simulation', exact: true }).click()
  await expect(page.getByText(/Service degraded/)).toBeVisible()
  await expect(page.getByText('No matching alerts.')).toBeVisible()
  await page.getByRole('link', { name: 'Hazard Map' }).click()
  await expect(page.getByText('No GPS coordinates to display.')).toBeVisible()
})
