import { z } from 'zod'
export const id = z.string().regex(/^[a-zA-Z0-9_-]{1,80}$/)
export const label = z.string().trim().min(1).max(160)
export const timestamp = z.iso.datetime({ offset: true })
export const ratio = z.number().min(0).max(1)
export const amount = z.number().nonnegative()
export const severity = z.enum(['High', 'Medium', 'Low'])
export const gps = z.strictObject({
  lat: z.number().min(-90).max(90),
  lng: z.number().min(-180).max(180),
  source: z.enum(['metadata', 'receiver', 'associated']),
  verified: z.boolean(),
  accuracyMeters: amount.nullish(),
  observedAt: timestamp.nullish(),
})
export const box = z
  .strictObject({ x: ratio, y: ratio, w: ratio.gt(0), h: ratio.gt(0) })
  .refine((b) => b.x + b.w <= 1 && b.y + b.h <= 1)
const record = z.strictObject({ id, sourceId: id, createdAt: timestamp, verified: z.literal(true) })
export const detection = record
  .extend({
    source: z.enum(['inference', 'review']),
    processingRef: id.nullish(),
    tripId: id.nullish(),
    at: timestamp.nullish(),
    location: label.nullish(),
    gps: gps.nullish(),
    observer: gps.nullish(),
    box: box.nullish(),
    confidence: ratio.nullish(),
    tracking: z.strictObject({ id, ageFrames: z.number().int().positive().nullish() }).nullish(),
    depth: z
      .strictObject({
        meters: amount,
        calibration: z.enum(['validated', 'unvalidated', 'unknown']),
        calibrationId: id.nullish(),
      })
      .refine((d) => d.calibration !== 'validated' || !!d.calibrationId)
      .nullish(),
    risk: z.strictObject({ level: severity, reason: label.nullish() }).nullish(),
  })
  .refine((d) => d.source !== 'inference' || !!d.processingRef)
function unique<T extends { id: string }>(items: T[]) {
  return new Set(items.map((e) => e.id)).size === items.length
}
const events = z.array(detection).max(500).refine(unique)
export const trip = record
  .extend({
    source: z.enum(['session', 'import']),
    title: label.nullish(),
    started: timestamp.nullish(),
    seconds: amount.nullish(),
    km: amount.nullish(),
    events: events.nullish(),
  })
  .refine((t) => t.events?.every((e) => e.tripId === t.id) ?? true)
export const alert = record.extend({
  source: z.literal('notification'),
  event: detection,
  acknowledged: z.boolean().nullable(),
  delivery: z.enum(['Off', 'Queued', 'Failed', 'Delivered']).nullish(),
  channel: z.enum(['email', 'buzzer', 'in-app']),
})
export const envelope = z.strictObject({ version: z.literal(1), asOf: timestamp })
export const overview = envelope.extend({
  events: events.nullable(),
  trips: z.array(trip).max(100).refine(unique).nullable(),
  alerts: z.array(alert).max(500).refine(unique).nullable(),
})
export const health = envelope.extend({
  status: z.enum(['online', 'degraded']),
  // Opaque service reference, scoped to the caller. Null until processing is ready.
  processingRef: id.nullable(),
  capabilities: z.strictObject({
    video: z.boolean(),
    notifications: z.boolean(),
    acknowledgement: z.boolean(),
  }),
})
export const notificationSettings = z.strictObject({
  emailConfigured: z.boolean(),
  buzzer: z.boolean(),
})
export const notificationChange = z.strictObject({
  address: z.email().max(254).nullable().optional(),
  buzzer: z.boolean().optional(),
})
export const settings = envelope.extend({ notifications: notificationSettings.nullable() })
export const settingsReceipt = settings.extend({
  applied: z.literal(true),
  changed: z.array(z.enum(['address', 'buzzer'])).min(1),
})
export const job = envelope
  .extend({
    id,
    status: z.enum(['queued', 'running', 'complete', 'failed', 'cancelled']),
    progress: ratio.nullish(),
    processingRef: id.nullish(),
    events: z
      .array(
        detection
          .safeExtend({ offset: amount, endOffset: amount.nullish() })
          .refine((e) => e.endOffset == null || e.endOffset > e.offset),
      )
      .max(500)
      .refine(unique)
      .nullish(),
  })
  .refine(
    (j) =>
      j.status !== 'complete' ||
      (j.processingRef &&
        j.events?.every(
          (e) =>
            e.source === 'inference' && e.sourceId === j.id && e.processingRef === j.processingRef,
        )),
  )
export type EventData = z.infer<typeof detection>
export type Level = z.infer<typeof severity>
export type Filter = Level | 'All'
export type Job = z.infer<typeof job>
export type Point = z.infer<typeof gps>
export type Health = z.infer<typeof health>
export type Overview = z.infer<typeof overview>
export type SettingsData = z.infer<typeof settings>
export function canAnalyze(h?: Health) {
  return !!(h?.status === 'online' && h.capabilities.video && h.processingRef)
}
