import { z } from 'zod'
import { amount, box, envelope, gps, id, label, ratio, timestamp } from './contracts'

export const liveRuntimeCapabilities = z.strictObject({
  liveStream: z.boolean(),
  tracking: z.boolean(),
  database: z.enum(['sqlite', 'postgresql', 'unavailable']),
  executionMode: z.enum(['cpu', 'gpu', 'unavailable']),
  processingRef: id.nullable(),
  trackerMethod: z.string().max(80).nullable(),
  statusReason: z.string().max(240).nullable(),
  inputSizePx: z.number().int().min(32).max(4096).nullable(),
})

export const liveStatusResponse = envelope.extend({
  status: z.enum(['ready', 'unavailable', 'degraded']),
  runtime: liveRuntimeCapabilities,
})

export const liveSessionSummary = z.strictObject({
  id,
  status: z.enum(['active', 'ended']),
  title: label.nullable(),
  startedAt: timestamp,
  endedAt: timestamp.nullable(),
  durationSeconds: amount.nullable(),
  distanceKm: amount.nullable(),
  framesProcessed: z.number().int().nonnegative(),
  framesDropped: z.number().int().nonnegative(),
  detectionCount: z.number().int().nonnegative(),
  hazardEventCount: z.number().int().nonnegative(),
  gpsSamplesCount: z.number().int().nonnegative(),
  processingRef: id.nullable(),
  executionMode: z.enum(['cpu', 'gpu', 'unavailable']),
})

export const liveSessionResponse = envelope.extend({
  session: liveSessionSummary,
})

export const liveRoutePoint = z.strictObject({
  lat: z.number().min(-90).max(90),
  lng: z.number().min(-180).max(180),
  accuracyMeters: amount.nullable(),
  speedMps: amount.nullable(),
  headingDeg: z.number().min(0).max(360).nullable(),
  observedAt: timestamp,
})

export const liveHazardObservation = z.strictObject({
  id,
  sessionId: id,
  trackId: id.nullable(),
  className: z.string().min(1).max(64),
  confidence: ratio,
  maxConfidence: ratio,
  hitCount: z.number().int().positive(),
  firstSeenAt: timestamp,
  lastSeenAt: timestamp,
  severity: z.null(),
  severityStatus: z.literal('unassessed'),
  locationStatus: z.enum(['approximate', 'unmapped']),
  locationAssociationMethod: z.enum(['camera_frame_gps_approximate', 'none_gps_unavailable']),
  gps: gps.nullable(),
  locationUncertaintyMeters: amount.nullable(),
  headingDeg: z.number().min(0).max(360).nullable(),
  speedMps: amount.nullable(),
  processingRef: id,
  box: box.nullable(),
})

export const liveSessionDetailResponse = envelope.extend({
  session: liveSessionSummary,
  route: z.array(liveRoutePoint),
  hazards: z.array(liveHazardObservation),
})

export const liveDetectionFrameItem = z.strictObject({
  box,
  confidence: ratio,
  classId: z.number().int().nonnegative(),
  className: z.string().min(1).max(64),
  trackId: id.nullable(),
  trackAgeFrames: z.number().int().positive().nullable(),
})

export const liveFrameResult = z.strictObject({
  version: z.literal(1),
  type: z.literal('result'),
  sessionId: id,
  frameId: z.number().int().nonnegative(),
  frameTimestampMs: z.number().int().nonnegative(),
  processedAt: timestamp,
  processingRef: id,
  executionMode: z.enum(['cpu', 'gpu']),
  sourceWidth: z.number().int().positive(),
  sourceHeight: z.number().int().positive(),
  inferenceMs: amount,
  latencyMs: amount,
  droppedFramesTotal: z.number().int().nonnegative(),
  trackerActive: z.boolean(),
  detections: z.array(liveDetectionFrameItem),
  newHazardEvents: z.array(liveHazardObservation),
  updatedHazardEvents: z.array(liveHazardObservation),
  gpsStatus: z.enum(['fresh', 'stale', 'unavailable']),
})

export const liveErrorFrame = z.strictObject({
  version: z.literal(1),
  type: z.literal('error'),
  code: z.string().min(1).max(64),
  message: z.string().min(1).max(240),
  frameId: z.number().int().nonnegative().nullable(),
})

export type LiveStatus = z.infer<typeof liveStatusResponse>
export type LiveSessionSummary = z.infer<typeof liveSessionSummary>
export type LiveRoutePoint = z.infer<typeof liveRoutePoint>
export type LiveHazardObservation = z.infer<typeof liveHazardObservation>
export type LiveFrameResult = z.infer<typeof liveFrameResult>
export type LiveErrorFrame = z.infer<typeof liveErrorFrame>
export type LiveDetectionItem = z.infer<typeof liveDetectionFrameItem>
