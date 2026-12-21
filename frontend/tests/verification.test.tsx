import { describe, it, expect, vi, afterEach } from 'vitest'
import { render, screen, fireEvent, cleanup } from '@testing-library/react'
import { transform } from '../src/shared/Overlay'
import { Toggle, Severity, Risk } from '../src/shared/ui'
import { identity } from '../owner/model-analytics/models'
import { gps, box, health } from '../src/domain/contracts'
import { rest, validOrigin } from '../src/api/client'
import { validateFile } from '../src/services/video'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.useRealTimers()
})
describe('contain geometry', () => {
  const rect = { x: 0.25, y: 0.25, w: 0.5, h: 0.5 }
  it('letterboxes a wide image', () =>
    expect(transform(rect, 800, 800, 1920, 1080)).toEqual({
      left: 200,
      top: 287.5,
      width: 400,
      height: 225,
    }))
  it('pillarboxes portrait video', () =>
    expect(transform(rect, 800, 400, 400, 800)).toEqual({
      left: 350,
      top: 100,
      width: 100,
      height: 200,
    }))
  it('rescales after rotation independently of pixel density', () => {
    vi.stubGlobal('devicePixelRatio', 3)
    expect(transform(rect, 360, 640, 360, 640)).toEqual({
      left: 90,
      top: 160,
      width: 180,
      height: 320,
    })
    expect(transform(rect, 640, 360, 640, 360).left).toBe(160)
  })
})
describe('boundaries', () => {
  it('rejects bad coordinates, identifiers and provenance', () => {
    expect(gps.safeParse({ lat: 91, lng: 5 }).success).toBe(false)
    expect(box.safeParse({ x: 0.9, y: 0, w: 0.2, h: 1 }).success).toBe(false)
    expect(identity.safeParse({ id: '../demo', version: '1' }).success).toBe(false)
    expect(health.safeParse({ status: 'online' }).success).toBe(false)
  })
  it('rejects non-origin API settings', () => {
    for (const value of [
      'javascript:alert(1)',
      'http://example.org',
      'https://user@example.org',
      'https://example.org/path',
      'https://example.org?key=x',
    ])
      expect(validOrigin(value)).toBe(false)
    expect(validOrigin('http://localhost:8000')).toBe(true)
  })
  it('fails closed on invalid response versions', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => Response.json({ version: 2 })),
    )
    await expect(
      rest('https://example.org').overview(new AbortController().signal),
    ).rejects.toThrow()
  })
  it('checks type, extension and size before preview', () => {
    expect(validateFile(new File(['v'], 'video.mp4', { type: 'video/mp4' }))).toBe('')
    expect(validateFile(new File([], 'empty.mp4', { type: 'video/mp4' }))).toBeTruthy()
    expect(validateFile(new File(['v'], 'script.html', { type: 'video/webm' }))).toBeTruthy()
  })
})
describe('accessible controls', () => {
  it('changes alert preferences', () => {
    const change = vi.fn()
    render(<Toggle label="Visual alerts" checked={false} onChange={change} />)
    fireEvent.click(screen.getByRole('switch', { name: 'Visual alerts' }))
    expect(change).toHaveBeenCalledWith(true)
  })
  it('communicates risk in text and supports filtering', () => {
    const change = vi.fn()
    render(
      <>
        <Risk level="High" />
        <Severity value="All" onChange={change} />
      </>,
    )
    expect(screen.getByText('High', { selector: 'span' })).toBeTruthy()
    fireEvent.change(screen.getByRole('combobox'), { target: { value: 'Low' } })
    expect(change).toHaveBeenCalledWith('Low')
  })
})
