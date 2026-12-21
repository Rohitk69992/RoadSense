import { z } from 'zod'
const id = z.string().regex(/^[a-zA-Z0-9_-]{1,80}$/)
const label = z.string().trim().min(1).max(160)
const ratio = z.number().min(0).max(1)
const positive = z.number().nonnegative()
export const severity = z.enum(['High', 'Medium', 'Low'])
export const gps = z.object({
  lat: z.number().min(-90).max(90),
  lng: z.number().min(-180).max(180),
})
export const box = z
  .object({ x: ratio, y: ratio, w: ratio.gt(0), h: ratio.gt(0) })
  .refine((b) => b.x + b.w <= 1 && b.y + b.h <= 1)
export const detection = z.object({
  id,
  tripId: id.nullable(),
  at: z.iso.datetime(),
  offset: positive,
  location: label,
  gps: gps.nullable(),
  box,
  confidence: ratio,
  tracking: z.object({ id, ageFrames: z.number().int().positive() }).nullable(),
  depth: z.object({ meters: positive, calibrated: z.boolean() }).nullable(),
  risk: z.object({ level: severity, reason: label }),
})
export const alert = z.object({
  eventId: id,
  acknowledged: z.boolean(),
  delivery: z.enum(['Off', 'Queued', 'Failed', 'Delivered']),
})
export const trip = z.object({
  id,
  title: label,
  started: z.iso.datetime(),
  seconds: positive,
  km: positive.nullable(),
  events: z.array(detection).max(500),
})
export const health = z.object({
  status: z.enum(['online', 'degraded']),
  detector: label.nullable(),
  stream: z.boolean(),
  location: z.boolean(),
})
export const metrics = {
  precision: 'Precision',
  recall: 'Recall',
  f1: 'F1',
  map50: 'mAP50',
  map5095: 'mAP50–95',
  small: 'AP small',
  medium: 'AP medium',
  large: 'AP large',
  fnr: 'False negative rate',
  fpr: 'False positive rate',
  latency: 'Latency (ms)',
  fps: 'FPS',
  size: 'Size (MB)',
}
export type MetricKey = keyof typeof metrics
export const metric = z.discriminatedUnion('kind', [
  z.object({ kind: z.enum(['Measured', 'Estimated', 'Simulated']), value: positive }),
  z.object({ kind: z.enum(['Unavailable', 'Pending']) }),
])
export const model = z
  .object({
    id,
    name: label,
    dataset: label,
    split: label,
    status: label,
    source: label,
    metrics: z.partialRecord(z.enum(Object.keys(metrics) as MetricKey[]), metric),
  })
  .refine((m) =>
    Object.entries(m.metrics).every(
      ([k, v]) => !v || !('value' in v) || ['latency', 'fps', 'size'].includes(k) || v.value <= 1,
    ),
  )
export const snapshot = z.object({
  version: z.literal(1),
  health,
  models: z.array(model).max(100),
  trips: z.array(trip).max(100),
  events: z.array(detection).max(500),
  alerts: z.array(alert).max(500),
})
export const session = z.object({ id, state: z.enum(['running', 'paused', 'stopped']) })
export const frame = z.object({
  version: z.literal(1),
  sessionId: id,
  at: z.iso.datetime(),
  fps: positive,
  latency: positive,
  events: z.array(detection).max(60),
})
export const job = z.object({
  id,
  status: z.enum(['queued', 'running', 'complete', 'failed', 'cancelled']),
  progress: ratio,
  events: z.array(detection).max(500),
})
export const email = z.email().max(254)
export type EventData = z.infer<typeof detection>
export type Level = z.infer<typeof severity>
export type Snapshot = z.infer<typeof snapshot>
export type Trip = z.infer<typeof trip>
export type Frame = z.infer<typeof frame>
export type Job = z.infer<typeof job>
export type Session = z.infer<typeof session>
export type Filter = Level | 'All'
export type Point = z.infer<typeof gps>
