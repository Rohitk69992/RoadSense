import { test, expect } from '@playwright/test'
test.skip(process.env.PREVIEW === '1')
test('simulated drive, pause, resume and trip export', async ({ page }) => {
  await page.goto('/drive')
  const sound = page.getByLabel('Audio warnings')
  await sound.click()
  await expect(sound).toHaveAttribute('aria-pressed', 'true')
  await sound.click()
  const fullscreen = page.getByLabel('Toggle fullscreen')
  await fullscreen.click()
  await expect(page.locator('.stage:fullscreen')).toBeVisible()
  await fullscreen.click()
  await expect(page.locator('.stage:fullscreen')).toHaveCount(0)
  await page.getByText('Start drive').click()
  await expect(page.getByRole('alert')).toContainText('High risk')
  await expect(page.locator('.box')).toContainText('#120')
  await page.screenshot({ path: 'test-results/drive.png' })
  await page.getByText('Pause', { exact: true }).click()
  await expect(page.locator('.box')).toHaveCount(0)
  await page.getByText('Resume').click()
  await page.getByText('Stop').click()
  await page.getByRole('link', { name: 'Trip History' }).click()
  await page.getByRole('searchbox').fill('simulated')
  await expect(page.getByText('Simulated drive').first()).toBeVisible()
  const download = page.waitForEvent('download')
  await page.getByText('Export JSON').click()
  expect((await download).suggestedFilename()).toContain('simulation-trip')
})
test('camera denial, disconnection, stop, navigation and late permission cleanup', async ({
  page,
}) => {
  await page.addInitScript(() => {
    let n = 0
    Object.defineProperty(navigator.mediaDevices, 'getUserMedia', {
      value: async () => {
        n++
        if (n === 1) throw new DOMException('Denied', 'NotAllowedError')
        if (n === 5) await new Promise((r) => setTimeout(r, 500))
        const canvas = document.createElement('canvas')
        const stream = canvas.captureStream(4)
        const track = stream.getVideoTracks()[0]
        const stop = track.stop.bind(track)
        track.stop = () => {
          stop()
          document.body.dataset.stops = String(Number(document.body.dataset.stops ?? 0) + 1)
        }
        canvas.getContext('2d')!.fillRect(0, 0, 100, 100)
        if (n === 2) setTimeout(() => track.dispatchEvent(new Event('ended')), 500)
        return stream
      },
    })
  })
  await page.goto('/drive')
  const start = page.getByText('Start drive')
  await page.getByLabel('Video source').selectOption('camera')
  await start.click()
  await expect(page.getByRole('alert')).toContainText('permission denied')
  await start.click()
  await expect(page.getByRole('alert')).toContainText('Camera disconnected')
  await start.click()
  await expect(page.getByText('Pause', { exact: true })).toBeVisible()
  await expect(page.locator('.box')).toHaveCount(0)
  await page.getByText('Stop').click()
  await expect(page.locator('body')).toHaveAttribute('data-stops', '2')
  await start.click()
  await expect(page.getByText('Pause', { exact: true })).toBeVisible()
  await page.getByRole('link', { name: 'Settings' }).click()
  await expect(page.locator('body')).toHaveAttribute('data-stops', '3')
  await page.getByRole('link', { name: 'Live Drive' }).click()
  await page.getByLabel('Video source').selectOption('camera')
  await start.click()
  await page.getByText('Stop').click()
  await expect(page.locator('body')).toHaveAttribute('data-stops', '4')
})
test('video validation, playback, cancel, timeline and removal', async ({ page }) => {
  await page.goto('/video')
  const input = page.locator('input[type=file]')
  await input.setInputFiles({ name: 'bad.txt', mimeType: 'text/plain', buffer: Buffer.from('bad') })
  await expect(page.getByRole('alert')).toContainText('MP4')
  const bytes = await page.evaluate(async () => {
    const c = document.createElement('canvas'),
      stream = c.captureStream(12)
    const recorder = new MediaRecorder(stream, { mimeType: 'video/webm' })
    const parts: Blob[] = []
    const saved = new Promise<Blob>((resolve) => {
      recorder.onstop = () => resolve(new Blob(parts))
    })
    recorder.ondataavailable = (e) => parts.push(e.data)
    recorder.start()
    for (let i = 0; i < 10; i++) {
      c.getContext('2d')!.fillRect(i * 10, 0, 10, 10)
      await new Promise((r) => setTimeout(r, 110))
    }
    recorder.stop()
    stream.getTracks().forEach((t) => t.stop())
    return Array.from(new Uint8Array(await (await saved).arrayBuffer()))
  })
  await input.setInputFiles({
    name: 'test.webm',
    mimeType: 'video/webm',
    buffer: Buffer.from(bytes),
  })
  const analyze = page.getByText('Simulate analysis')
  await analyze.click()
  await page.getByText('Cancel', { exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('cancelled')
  await analyze.click()
  await expect(page.getByText('3 events above threshold')).toBeVisible()
  for (const [index, level] of ['High', 'Medium', 'Low'].entries()) {
    await page.locator('.timeline button').nth(index).click()
    await expect(page.locator('.box')).toContainText(level)
    await page.waitForFunction(() => !document.querySelector('video')?.seeking)
    await expect(page.locator('.box')).toContainText(level)
  }
  await page.screenshot({ path: 'test-results/analysis.png' })
  await expect(page.locator('.box').first()).toBeVisible()
  await page.getByText('Remove').click()
  await expect(input).toHaveCount(1)
})
test('map and severity, alert acknowledgement, API failure recovery', async ({ page }) => {
  await page.goto('/map')
  await page.getByLabel('Severity').selectOption('High')
  await expect(page.locator('.scroll-list button')).toHaveCount(2)
  await page.locator('.scroll-list button').filter({ hasText: 'Hosur Road' }).click()
  await expect(page.getByRole('heading', { name: 'Hosur Road' })).toBeVisible()
  await page.getByRole('link', { name: 'Alert Center' }).click()
  await page.getByText('Acknowledge', { exact: true }).first().click()
  await expect(page.getByText('Acknowledged', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Simulation', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('Backend unavailable')
  await expect(page.getByText('MG Road')).toHaveCount(0)
  await page.getByRole('button', { name: 'API mode' }).click()
  await expect(page.getByText('MG Road')).toBeVisible()
})
