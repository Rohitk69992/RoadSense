import type { EventData } from '../domain/contracts'
export const date = (value?: string | null) =>
  value
    ? new Date(value).toLocaleString('en-GB', {
        year: 'numeric',
        day: 'numeric',
        month: 'short',
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
      })
    : 'Time unavailable'
export const clock = (s: number | null | undefined) =>
  s == null
    ? 'Duration unavailable'
    : [Math.floor(s / 3600), Math.floor(s / 60) % 60, Math.floor(s) % 60]
        .map((n) => String(n).padStart(2, '0'))
        .join(':')
export function distance(e: EventData) {
  if (!e.depth) return 'Distance unavailable'
  if (e.depth.calibration !== 'validated') return 'Unvalidated estimate'
  return e.depth.meters + ' m · validated'
}
export function position(e: EventData) {
  if (!e.gps) return 'GPS unavailable'
  if (!e.gps.verified) return 'GPS unverified'
  const { lat, lng, accuracyMeters, source } = e.gps
  return (
    lat +
    ', ' +
    lng +
    ' · ' +
    source +
    ' · ' +
    (accuracyMeters == null ? 'accuracy unknown' : '±' + accuracyMeters + ' m')
  )
}
export function title(e: EventData) {
  return e.location ?? 'Location unavailable'
}
export function confidence(value: number | null | undefined) {
  return value == null ? 'Confidence unavailable' : Number((value * 100).toFixed(2)) + '%'
}
