import { describe, it, expect, vi, afterEach } from 'vitest'
import { buildArchive, project } from '../owner/model-analytics/registry'
import { catalog, model, comparable } from '../owner/model-analytics/models'
import { canAnalyze, detection, gps, health, job, overview, trip } from '../src/domain/contracts'
import { distance, position, clock, confidence } from '../src/shared/format'
import { rest, isFresh } from '../src/api/client'

const now = new Date().toISOString()
const record = { id: 'test', createdAt: now, sourceId: 'example', verified: true }
const event = { ...record, source: 'review' }
const base = { version: 1, asOf: now }
const directory = {
  id: 'new',
  experimentId: 'trial',
  name: 'Unlisted architecture',
  status: 'Planned',
  updatedAt: now,
  version: null,
  dataset: 'test',
  evaluation: null,
  trainingCompleted: null,
  deployment: null,
}
const capability = {
  compatible: true,
  accepted: true,
  ready: true,
  adapterId: 'test',
  capabilities: ['video'],
  rollback: null,
}
const result = {
  sourceId: 'test',
  configuration: 'test',
  dataset: 'test',
  split: 'val',
  resolution: 320,
  metrics: { recall: 0 },
  protocolId: 'test',
  hardware: 'test',
}
afterEach(() => vi.unstubAllGlobals())
describe('record integrity', () => {
  it('rejects legacy data, unverified records and absent source types', () => {
    for (const x of [
      { ...event, source: 'simulation' },
      { ...event, verified: false },
      { id: 'bogus' },
      { ...event, source: 'inference' },
    ])
      expect(detection.safeParse(x).success).toBe(false)
    expect(
      overview.safeParse({ ...base, events: [event, event], trips: [], alerts: [] }).success,
    ).toBe(false)
  })
  it('preserves absent values separately from measured zero', () => {
    const parsed = detection.parse(event)
    expect(position(parsed)).toBe('GPS unavailable')
    expect(distance(parsed)).toBe('Distance unavailable')
    expect(confidence(parsed.confidence)).toContain('unavailable')
    expect(clock(undefined)).toContain('unavailable')
    expect(clock(0)).toBe('00:00:00')
    expect(trip.parse({ ...record, source: 'session' }).events).toBeUndefined()
  })
  it('requires GPS provenance and validated calibration', () => {
    expect(gps.safeParse({ lat: 1, lng: 2 }).success).toBe(false)
    const e = detection.parse({
      ...event,
      gps: { lat: 1, lng: 2, source: 'metadata', verified: false },
      depth: { meters: 5, calibration: 'unvalidated' },
    })
    expect(position(e)).toContain('unverified')
    expect(distance(e)).not.toContain('5')
    expect(
      detection.safeParse({ ...event, depth: { meters: 5, calibration: 'validated' } }).success,
    ).toBe(false)
  })
  it('accepts empty and unavailable resources independently', () => {
    const data = overview.parse({ ...base, events: [], trips: null, alerts: null })
    expect(data.events).toEqual([])
    expect(data.trips).toBeNull()
  })
  it('requires an online video capability and a public readiness reference', () => {
    const h = {
      ...base,
      status: 'online',
      capabilities: { video: true, notifications: false, acknowledgement: false },
      detector: { loaded: false, inferenceReady: true, model: { id: 'test', version: 'v1' } },
    }
    expect(health.safeParse(h).success).toBe(false)
    const ready = { ...base, status: 'online', capabilities: h.capabilities, processingRef: 'ref' }
    expect(canAnalyze(health.parse({ ...ready, processingRef: null }))).toBe(false)
    expect(canAnalyze(health.parse({ ...ready, status: 'degraded' }))).toBe(false)
    expect(
      canAnalyze(health.parse({ ...ready, capabilities: { ...h.capabilities, video: false } })),
    ).toBe(false)
    expect(canAnalyze(health.parse(ready))).toBe(true)
    expect(health.safeParse({ ...ready, detector: h.detector }).success).toBe(false)
    expect(rest('https://example.org')).not.toHaveProperty('models')
  })
  it('does not interpret absent results as a successful analysis', () => {
    const complete = {
      ...base,
      id: 'job',
      status: 'complete',
      processingRef: 'ref',
    }
    const valid = {
      ...event,
      source: 'inference',
      sourceId: 'job',
      offset: 0,
      processingRef: 'ref',
    }
    expect(job.safeParse({ ...complete, events: [valid] }).success).toBe(true)
    for (const extra of [
      { model: { id: 'test', version: 'v1' } },
      { experimentId: 'internal' },
      { sourceId: 'other' },
      { processingRef: 'other' },
    ]) {
      expect(job.safeParse({ ...complete, events: [{ ...valid, ...extra }] }).success).toBe(false)
    }
    expect(job.safeParse({ ...complete, events: [], model: { id: 'test' } }).success).toBe(false)
    expect(job.safeParse(complete).success).toBe(false)
    expect(job.safeParse({ ...complete, events: [] }).success).toBe(true)
    expect(job.safeParse({ ...complete, events: [{ ...event, offset: 0 }] }).success).toBe(false)
  })
  it('rejects expired, future and out-of-job responses', async () => {
    expect(isFresh(new Date(Date.now() - 61000).toISOString())).toBe(false)
    expect(isFresh(new Date(Date.now() + 60000).toISOString())).toBe(false)
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => Response.json({ ...base, id: 'other', status: 'running' })),
    )
    await expect(
      rest('https://example.org').poll('requested', new AbortController().signal),
    ).rejects.toThrow()
  })
  it('rejects HTML masquerading as a successful mutation', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response('<html/>')),
    )
    await expect(rest('https://example.org').acknowledge('id')).rejects.toThrow()
  })
})
describe('extensible model discovery', () => {
  it('projects the tracked registry without exposing checkpoints or profiling values', () => {
    const snapshot = buildArchive()
    if (!snapshot) return // Source archives without Git deliberately show unavailable.
    const values = snapshot.catalog.models
    expect(values.map((m) => m.name)).toEqual(
      expect.arrayContaining([
        'YOLO11n',
        'YOLO11x',
        'YOLO26x',
        'RF-DETR Large',
        'D-FINE Large',
        'RF-DETR 2XL',
      ]),
    )
    expect(values.some((m) => m.evaluation?.metrics.map50 !== undefined)).toBe(true)
    expect(values.filter((m) => m.status === 'Planned').every((m) => !m.evaluation)).toBe(true)
    expect(JSON.stringify(snapshot)).not.toMatch(/checkpoint|\.pt\b|[a-z]:\\\\/i)
  })
  it('accepts new registry rows and drops private columns', () => {
    const csv =
      'experiment_id,model_architecture,status,dataset_version,updated_at,notes\nX7,New detector,TRAINABLE_OPTIMIZED,roads,' +
      now +
      ',"private,omitted"'
    const row = project(csv, 'a'.repeat(40)).catalog.models[0]
    expect(row.name).toBe('New detector')
    expect(JSON.stringify(row)).not.toContain('private')
    expect(() => project(csv.replace('New detector', '../a'), 'a'.repeat(40))).toThrow()
  })
  it('keeps partial measurements and genuine zero, excluding unknown keys', () => {
    const m = model.parse({
      ...directory,
      status: 'Evaluated',
      evaluation: { ...result, metrics: { recall: 0, alpha: 5 } },
    })
    expect(m.evaluation?.metrics).toEqual({ recall: 0 })
    expect(m.evaluation?.metrics.precision).toBeUndefined()
    expect(
      model.safeParse({ ...directory, evaluation: { ...result, metrics: { recall: 2 } } }).success,
    ).toBe(false)
  })
  it('prevents untrained or unaccepted deployment and has no activation transport', () => {
    const active = { id: 'new', version: 'v1' }
    const m = {
      ...directory,
      version: 'v1',
      status: 'Active',
      evaluation: result,
      deployment: capability,
    }
    expect(catalog.safeParse({ models: [m], active }).success).toBe(false)
    expect(
      catalog.safeParse({
        models: [{ ...m, trainingCompleted: true, deployment: { ...capability, accepted: false } }],
        active,
      }).success,
    ).toBe(false)
    expect(catalog.safeParse({ models: [{ ...m, trainingCompleted: true }], active }).success).toBe(
      true,
    )
    expect(catalog.safeParse({ models: [directory], active }).success).toBe(false)
    expect(rest('https://example.org')).not.toHaveProperty('activate')
  })
  it('requires matched comparison settings', () => {
    const a = model.parse({ ...directory, status: 'Evaluated', evaluation: result })
    expect(comparable(a, a)).toBe(true)
    for (const v of [
      { hardware: null },
      { resolution: 480 },
      { split: 'test' },
      { protocolId: null },
    ])
      expect(comparable(a, model.parse({ ...a, evaluation: { ...result, ...v } }))).toBe(false)
  })
})
