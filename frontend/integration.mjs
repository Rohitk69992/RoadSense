import { chromium } from '@playwright/test'
import assert from 'node:assert/strict'
import { join } from 'node:path'
import process from 'node:process'
const { RS_ORIGIN: baseURL, RS_TEST_PASSWORD: password, FIXTURES } = process.env
assert(baseURL.startsWith('http://127.0.0.1:') && password)
const browser = await chromium.launch({
  args: [
    '--disable-gpu',
    '--disable-background-networking',
    '--use-fake-device-for-media-stream',
    '--use-fake-ui-for-media-stream',
    '--use-file-for-fake-video-capture=' + join(FIXTURES, 'camera.y4m'),
  ],
})
const page = await browser.newPage({
  baseURL,
  permissions: ['camera', 'geolocation'],
  geolocation: { latitude: 1, longitude: 2, accuracy: 4 },
})
page.setDefaultTimeout(25000)
const button = (name) => page.getByRole('button', { name, exact: true })
const step = (msg) => console.log(msg)
let latest
page.on('response', async (r) => {
  if (r.ok() && new URL(r.url()).pathname.endsWith('/frame')) {
    try {
      latest = await r.json()
    } catch {
      /* stopped request */
    }
  }
})
const dev = await page.context().newCDPSession(page)
await dev.send('Performance.enable')
const read = async () =>
  Object.fromEntries(
    (await dev.send('Performance.getMetrics')).metrics.map((m) => [m.name, m.value]),
  )
const errors = []
page.on('pageerror', (e) => errors.push(e.name))
page.on('response', (r) => {
  if (r.status() >= 400 && r.status() !== 401)
    step(r.status() + ' ' + new URL(r.url()).pathname.split('/').slice(0, 4).join('/'))
})
const login = async (email, create = false) => {
  if (create) await button('Create account').click()
  await page.getByLabel('Email', { exact: true }).fill(email)
  await page.getByLabel(/Passphrase/).fill(password)
  await page.locator('form button').click()
  await page.getByRole('heading', { name: 'Command Center' }).waitFor()
}
try {
  await page.goto('/workspace')
  await login('driver@example.org', true)
  await page.reload()
  await page.getByRole('heading', { name: 'Command Center' }).waitFor()
  assert.equal((await page.request.get('/private')).status(), 403)
  step('Session restored and restriction enforced')
  await page.goto('/settings')
  await page.getByLabel('Audible live advisories').check()
  await button('Apply preferences').click()
  await page.getByText(/Configuration confirmed/).waitFor()
  await page.goto('/live')
  await button('Start trip').click()
  await button('End trip').waitFor()
  await page.getByLabel(/Record device/).check()
  const initial = await read()
  const consent=page.waitForResponse(r=>r.request().method()==='PUT'&&r.url().includes('/location')&&r.ok())
  await button('Start camera').click()
  await consent
  await page.context().setGeolocation({latitude:1,longitude:2,accuracy:4})
  await page.getByText(/Possible pothole/).waitFor()
  await page.getByText(/Observer ·/).waitFor()
  await page
    .getByText(/Frame [5-9]\d* ·/)
    .first()
    .waitFor()
  step(await page.getByText(/ms inference/).innerText())
  const final = await read()
  step(
    'Renderer task seconds ' +
      (final.TaskDuration - initial.TaskDuration).toFixed(3) +
      ' over ' +
      (final.Timestamp - initial.Timestamp).toFixed(3) +
      's',
  )
  const paired=await page.waitForResponse(async r=>{
    if(!r.ok()||!new URL(r.url()).pathname.endsWith('/frame'))return false
    const data=await r.json()
    return data.observer&&data.detections.length>0
  })
  assert((await paired.json()).observer)
  assert(latest?.detections?.length)
  assert(
    await page.locator('canvas').evaluate((c, b) => {
      const ctx = c.getContext('2d')
      const pixel = ctx.getImageData(
        Math.round(b.x * c.width),
        Math.round((b.y + b.h / 2) * c.height),
        1,
        1,
      ).data
      return pixel[0] > 200 && pixel[1] > 200 && pixel[2] < 130
    }, latest.detections[0].box),
  )

  await button('Stop camera').click()
  await button('Start camera').waitFor()
  assert(await page.locator('video').evaluate((v) => v.srcObject === null))
  await button('End trip').click()
  await button('Start trip').waitFor()
  await page.goto('/map')
  await page.getByText(/Blue circles/).waitFor()
  await page.route('https://tile.openstreetmap.org/**', (route) => route.abort())
  await button('Load map').click()
  await page.locator('.leaflet-overlay-pane path').first().waitFor({ state: 'attached' })
  step('Observer marker, camera cleanup and trip verified')
  await page.goto('/alerts')
  await button('Acknowledge').first().click()
  await page.getByText('Acknowledged', { exact: true }).first().waitFor()
  await page.goto('/trips')
  await page.getByText('Export selected trip with locations').waitFor()
  await page.goto('/video')
  await page.locator('input[type=file]').setInputFiles(join(FIXTURES, 'check.mp4'))
  await button('Upload and analyze').click()
  await page.getByText(/matching events/).waitFor({ timeout: 60000 })
  await page.getByText('Download annotated video').waitFor()
  step('Video inference rendered')
  await page.goto('/settings')
  await button('Sign out').click()
  await page.getByRole('heading', { name: 'Sign in' }).waitFor()
  await page.goto('/workspace')
  await login('ops@example.org')
  await page.goto('/private')
  await page.getByRole('heading', { name: 'artifacts' }).waitFor()
  assert.deepEqual(errors, [])
  step('Sign out and private dashboard passed')
} catch (e) {
  step('Failed on ' + new URL(page.url()).pathname)
  step(
    await page
      .locator('h1,h2,[role=alert],[role=status]')
      .allTextContents()
      .then((x) => x.slice(0, 10)),
  )
  step(errors)
  throw e
} finally {
  await browser.close()
}
