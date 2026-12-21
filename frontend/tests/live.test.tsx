import { describe, it, expect, afterEach, vi } from 'vitest'
import { render, screen, cleanup } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { Provider } from '../src/app/state'
import { transform } from '../src/shared/Overlay'
import { packFramePacket, toWsOrigin } from '../src/api/liveClient'
import { liveFrameResult, liveHazardObservation, liveStatusResponse } from '../src/domain/liveContracts'
import LiveDetection from '../src/features/LiveDetection'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('live detection transport and geometry', () => {
  it('converts HTTP origins to WebSocket origins safely', () => {
    expect(toWsOrigin('http://127.0.0.1:8000')).toBe('ws://127.0.0.1:8000')
    expect(toWsOrigin('https://roadsense.example')).toBe('wss://roadsense.example')
  })

  it('packs 12-byte big-endian header matching backend struct >IQ', () => {
    const body = new Uint8Array([0xff, 0xd8, 0xff, 0xe0]).buffer
    const packet = packFramePacket(42, 1734780000123, body)
    const view = new DataView(packet)
    expect(packet.byteLength).toBe(16)
    expect(view.getUint32(0, false)).toBe(42)
    expect(Number(view.getBigUint64(4, false))).toBe(1734780000123)
    expect(Array.from(new Uint8Array(packet, 12))).toEqual([0xff, 0xd8, 0xff, 0xe0])
  })

  it('mirrors normalized bounding boxes correctly inside letterboxed frames', () => {
    const rect = { x: 0.1, y: 0.2, w: 0.2, h: 0.3 }
    const normal = transform(rect, 1000, 1000, 1000, 1000, false)
    const mirrored = transform(rect, 1000, 1000, 1000, 1000, true)
    expect(normal.left).toBeCloseTo(100)
    expect(mirrored.left).toBeCloseTo(700)
    expect(mirrored.width).toBeCloseTo(200)
  })

  it('rejects internal model/experiment fields on public live contracts', () => {
    const now = new Date().toISOString()
    expect(
      liveStatusResponse.safeParse({
        version: 1,
        asOf: now,
        status: 'ready',
        runtime: {
          liveStream: true,
          tracking: true,
          database: 'sqlite',
          executionMode: 'cpu',
          processingRef: 'rs-abc123def456',
          trackerMethod: 'ByteTrack-Kalman-SciPy',
          statusReason: 'ok',
          inputSizePx: 640,
        },
      }).success,
    ).toBe(true)

    const validFrame = {
      version: 1,
      type: 'result',
      sessionId: 'ses-1',
      frameId: 1,
      frameTimestampMs: 1000,
      processedAt: now,
      processingRef: 'rs-abc123def456',
      executionMode: 'cpu',
      sourceWidth: 640,
      sourceHeight: 480,
      inferenceMs: 120.5,
      latencyMs: 145.2,
      droppedFramesTotal: 0,
      trackerActive: true,
      detections: [],
      newHazardEvents: [],
      updatedHazardEvents: [],
      gpsStatus: 'unavailable',
    }
    expect(liveFrameResult.safeParse(validFrame).success).toBe(true)
    expect(liveFrameResult.safeParse({ ...validFrame, model: 'secret' }).success).toBe(false)
    expect(
      liveHazardObservation.safeParse({
        id: 'hz-1',
        sessionId: 'ses-1',
        trackId: 'ses-t1',
        className: 'pothole',
        confidence: 0.72,
        maxConfidence: 0.81,
        hitCount: 3,
        firstSeenAt: now,
        lastSeenAt: now,
        severity: 'High', // Forbidden: must remain null / unassessed
        severityStatus: 'unassessed',
        locationStatus: 'unmapped',
        locationAssociationMethod: 'none_gps_unavailable',
        gps: null,
        locationUncertaintyMeters: null,
        headingDeg: null,
        speedMps: null,
        processingRef: 'rs-abc123def456',
        box: null,
      }).success,
    ).toBe(false)
  })

  it('renders clean unavailable states with zero fabricated metrics on initial mount', () => {
    vi.stubGlobal(
      'ResizeObserver',
      class {
        observe() {}
        disconnect() {}
        unobserve() {}
      },
    )
    render(
      <Provider>
        <MemoryRouter>
          <LiveDetection />
        </MemoryRouter>
      </Provider>,
    )
    expect(screen.getByText(/Research prototype/i)).toBeTruthy()
    expect(screen.getByText(/No confirmed hazard observations recorded/i)).toBeTruthy()
    expect(screen.getAllByText('Unavailable').length).toBeGreaterThanOrEqual(4)
  })
})
