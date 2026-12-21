import { snapshot, type EventData, type Job, type Trip, type Level } from '../domain/contracts'
import type { Gateway } from '../api/client'
const sites: [string, number, number, Level][] = [
  ['MG Road', 12.9756, 77.607, 'High'],
  ['Richmond Road', 12.9654, 77.601, 'Medium'],
  ['Cubbon Road', 12.9805, 77.597, 'Low'],
  ['Residency Road', 12.971, 77.608, 'Medium'],
  ['Hosur Road', 12.957, 77.605, 'High'],
  ['Palace Road', 12.987, 77.586, 'Low'],
  ['Indiranagar', 12.974, 77.637, 'Medium'],
  ['Lalbagh Road', 12.958, 77.583, 'Low'],
]
function event(i: number, offset: number, ms: number, tripId: string | null): EventData {
  const [location, lat, lng, level] = sites[i % sites.length]
  return {
    id: 'sample-' + i,
    tripId,
    at: new Date(ms).toISOString(),
    offset,
    location,
    gps: tripId ? { lat, lng } : null,
    box: { x: 0.44, y: 0.74, w: 0.15, h: 0.075 },
    confidence: [0.94, 0.88, 0.79][i % 3],
    tracking: { id: String(120 + i), ageFrames: 8 },
    depth: { meters: [6, 12, 21][i % 3], calibrated: false },
    risk: {
      level,
      reason: level === 'High' ? 'In the projected wheel path' : 'Near the driving lane',
    },
  }
}
export function createSimulation(): Gateway {
  const now = Date.now()
  const trips: Trip[] = ['Central Bengaluru', 'Shivaji Nagar', 'South Bengaluru'].map(
    (title, i) => {
      const started = now - [2100, 22000, 90000][i] * 1000
      const id = 'demo-' + i
      return {
        title,
        id,
        started: new Date(started).toISOString(),
        seconds: [1920, 1280, 2350][i],
        km: [11.8, 7.3, 14.6][i],
        events: [0, 1, 2]
          .slice(0, i === 2 ? 2 : 3)
          .map((j) => event(i * 3 + j, 1200 - j * 300, started + (1200 - j * 300) * 1000, id)),
      }
    },
  )
  const events = trips.flatMap((t) => t.events).sort((a, b) => b.at.localeCompare(a.at))
  const data = snapshot.parse({
    version: 1,
    health: { status: 'online', detector: 'Simulation', stream: true, location: true },
    trips,
    events,
    alerts: events.map((e) => ({ eventId: e.id, acknowledged: false, delivery: 'Off' })),
    models: ['YOLO11n', 'YOLO11x', 'YOLO26x', 'RF-DETR Large', 'D-FINE Large', 'RF-DETR 2XL'].map(
      (name, i) => ({
        id: i ? 'EXP-00' + (i + 1) : 'EXP-001-LOCAL-CONT',
        name,
        dataset: 'roadsense_pothole_v1',
        split: 'val',
        status: i ? (i > 2 ? 'Compatibility pending' : 'Pending') : 'Complete',
        source: i
          ? 'Registry snapshot · b52942a'
          : 'Common evaluation · RTX 3050 · recall/FNR at 0.25 · negative-image FPR',
        metrics: i
          ? {}
          : Object.fromEntries(
              Object.entries({
                map50: 0.42411,
                map5095: 0.19735,
                small: 0.01338,
                medium: 0.12622,
                large: 0.18886,
                recall: 0.38069,
                fnr: 0.61931,
                fpr: 0.07333,
                latency: 15.83,
                fps: 63.18,
              }).map(([k, value]) => [k, { kind: 'Measured', value }]),
            ),
      }),
    ),
  })
  let active: Job
  return {
    async read(signal) {
      signal.throwIfAborted()
      return structuredClone(data)
    },
    async acknowledge(id) {
      const a = data.alerts.find((a) => a.eventId === id)
      if (a) a.acknowledged = true
    },
    async configure() {
      /* No external delivery in simulation. */
    },
    async analyze(_, seconds) {
      active = {
        id: 'test',
        status: 'running',
        progress: 0,
        events: [0, 1, 2].map((i) => event(i, (seconds * (i + 1)) / 4, now, null)),
      }
      return { ...active, events: [] }
    },
    async poll() {
      active.progress = Math.min(1, active.progress + 0.25)
      if (active.progress === 1) active.status = 'complete'
      return { ...active, events: active.status === 'complete' ? active.events : [] }
    },
    async cancel() {
      active.status = 'cancelled'
    },
    async start() {
      return { id: crypto.randomUUID(), state: 'running' }
    },
    async control(id, state) {
      return { id, state }
    },
    sample(seconds) {
      const i = Math.floor(seconds / 8)
      return seconds % 8 < 2 || seconds % 8 > 6
        ? []
        : [{ ...event(i, i * 8 + 2, Date.now(), null), location: 'Test track' }]
    },
    record(trip) {
      data.trips = [trip, ...data.trips].slice(0, 100)
      data.events = [...trip.events, ...data.events].slice(0, 500)
      data.alerts = [
        ...trip.events.map((e) => ({
          eventId: e.id,
          delivery: 'Off' as const,
          acknowledged: false,
        })),
        ...data.alerts,
      ].slice(0, 500)
    },
  }
}
