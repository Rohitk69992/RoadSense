import { describe, it, expect, vi, afterEach } from 'vitest'
import { render, screen, fireEvent, cleanup } from '@testing-library/react'
import { transform } from './shared/Overlay'
import { Toggle, Severity, Risk } from './shared/ui'
import { gps, box, snapshot, metric, session } from './domain/contracts'
import { createSimulation } from './development/fixtures'
import { rest, validOrigin } from './api/client'
import { subscribe } from './api/stream'
import { validateFile } from './services/video'
import { release } from './services/camera'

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
    expect(session.safeParse({ id: '../demo', state: 'paused' }).success).toBe(false)
    expect(metric.safeParse({ kind: 'Measured' }).success).toBe(false)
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
      vi.fn(async () => new Response('{"version":2}')),
    )
    await expect(rest('https://example.org').read(new AbortController().signal)).rejects.toThrow()
  })
  it('checks type, extension and size before preview', () => {
    expect(validateFile(new File(['v'], 'video.mp4', { type: 'video/mp4' }))).toBe('')
    expect(validateFile(new File([], 'empty.mp4', { type: 'video/mp4' }))).toBeTruthy()
    expect(validateFile(new File(['v'], 'script.html', { type: 'video/webm' }))).toBeTruthy()
  })
  it('stops all tracks', () => {
    const stop = vi.fn()
    release({ getTracks: () => [{ stop }, { stop }] } as unknown as MediaStream)
    expect(stop).toHaveBeenCalledTimes(2)
  })
  it('isolates fixture mutations and contains no invented metrics', async () => {
    const api = createSimulation(),
      signal = new AbortController().signal
    const data = snapshot.parse(await api.read(signal))
    expect(data.models).toHaveLength(6)
    expect(data.models.slice(1).every((m) => !Object.keys(m.metrics).length)).toBe(true)
    expect(data.models[0].metrics.map50).toEqual({ kind: 'Measured', value: 0.42411 })
    await api.acknowledge(data.alerts[0].eventId)
    expect((await api.read(signal)).alerts[0].acknowledged).toBe(true)
    expect((await createSimulation().read(signal)).alerts[0].acknowledged).toBe(false)
  })
  it('drops stale frames, reconnects, and cancels retries on disposal', () => {
    vi.useFakeTimers()
    class Socket {
      static all: Socket[] = []
      onclose = () => {}
      onmessage = (_e: { data: string }) => {
        void _e
      }
      constructor() {
        Socket.all.push(this)
      }
      close() {
        this.onclose()
      }
    }
    vi.stubGlobal('WebSocket', Socket)
    const receive = vi.fn()
    const dispose = subscribe('https://example.org', 'id', receive, vi.fn())
    const message = (at: string) => ({
      data: JSON.stringify({ version: 1, sessionId: 'id', at, events: [], latency: 10, fps: 5 }),
    })
    Socket.all[0].onmessage(message(new Date(0).toISOString()))
    expect(receive).not.toHaveBeenCalled()
    Socket.all[0].onmessage(message(new Date().toISOString()))
    expect(receive).toHaveBeenCalledOnce()
    vi.advanceTimersByTime(4001)
    expect(receive).toHaveBeenLastCalledWith(null)
    expect(Socket.all).toHaveLength(2)
    dispose()
    vi.advanceTimersByTime(20000)
    expect(Socket.all).toHaveLength(2)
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
