import { readFile } from 'node:fs/promises'
import { test, expect, type Page } from '@playwright/test'
test('video selection, validation and playback remain local without a service', async ({
  page,
}) => {
  const requests: string[] = []
  page.on('request', (r) => {
    if (r.url().includes('/api/v1/')) requests.push(r.url())
  })
  await page.goto('/video')
  const input = page.locator('input[type=file]')
  await input.setInputFiles({ name: 'bad.txt', mimeType: 'text/plain', buffer: Buffer.from('bad') })
  await expect(page.getByRole('alert')).toContainText('MP4')
  await loadTestVideo(page)
  await expect(page.getByRole('button', { name: 'Upload and analyze' })).toBeDisabled()
  await expect(page.locator('video')).toBeVisible()
  await page.locator('video').evaluate((video: HTMLVideoElement) => video.play())
  await expect
    .poll(() => page.locator('video').evaluate((video: HTMLVideoElement) => video.currentTime))
    .toBeGreaterThan(0)
  await expect(page.locator('.box,progress,.timeline button')).toHaveCount(0)
  await expect(page.getByText('Export JSON')).toHaveCount(0)
  expect(requests).toEqual([])
  await page.getByText('Remove').click()
  await expect(input).toHaveCount(1)
})
async function loadTestVideo(page: Page) {
  const input = page.locator('input[type=file]')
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
}

test('intercepted job contract requires explicit upload, supports cancel and validated result seeking', async ({
  page,
}) => {
  const processingRef = 'ref'
  let posts = 0,
    deleted = false
  await page.route('**/api/v1/**', (route) => {
    const req = route.request(),
      path = new URL(req.url()).pathname
    const stamp = { asOf: new Date().toISOString(), version: 1 }
    if (path.endsWith('/health'))
      return route.fulfill({
        json: {
          ...stamp,
          status: 'online',
          processingRef,
          capabilities: { video: true, notifications: false, acknowledgement: false },
        },
      })
    if (path.endsWith('/overview'))
      return route.fulfill({ json: { ...stamp, alerts: null, events: null, trips: null } })
    if (req.method() === 'DELETE') {
      deleted = true
      return route.fulfill({ status: 204 })
    }
    if (req.method() === 'POST') posts++
    const running = posts === 1
    return route.fulfill({
      json: {
        ...stamp,
        id: 'test-job',
        status: running ? 'running' : 'complete',
        processingRef,
        events: running
          ? null
          : [
              {
                id: 'test-event',
                source: 'inference',
                sourceId: 'test-job',
                processingRef,
                createdAt: stamp.asOf,
                verified: true,
                offset: 0.3,
                endOffset: 0.5,
                box: { x: 0.3, y: 0.4, w: 0.2, h: 0.1 },
              },
            ],
      },
    })
  })
  await page.goto('/settings')
  await page.getByLabel('FastAPI origin').fill(new URL(page.url()).origin)
  await page.getByText('Connect to API').click()
  await page.getByRole('link', { name: 'Video Analysis' }).click()
  await loadTestVideo(page)
  const upload = page.getByRole('button', { name: 'Upload and analyze' })
  await expect(upload).toBeEnabled()
  expect(posts).toBe(0)
  await upload.click()
  await expect(page.getByText('running', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Cancel' }).click()
  await expect.poll(() => deleted).toBe(true)
  await expect(page.getByText('Export JSON')).toHaveCount(0)
  await upload.click()
  await page.locator('.timeline button').click()
  await expect(page.locator('.box')).toBeVisible()
  await expect(page.locator('.box')).toContainText('Confidence unavailable')
  await expect(page.getByText('Analysis complete', { exact: false })).toBeVisible()
  const download = page.waitForEvent('download')
  await page.getByText('Export JSON').click()
  const raw = await readFile(await (await download).path(), 'utf8')
  expect(JSON.parse(raw).data.events[0].sourceId).toBe('test-job')
  expect(raw).not.toMatch(/model|experiment|registry|dataset|checkpoint/i)
})
