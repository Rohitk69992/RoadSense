import { z } from 'zod'
import {
  job,
  session,
  snapshot,
  type Snapshot,
  type Job,
  type Session,
  type Trip,
} from '../domain/contracts'

export interface Gateway {
  read(signal: AbortSignal): Promise<Snapshot>
  acknowledge(id: string): Promise<void>
  configure(address: string | null, buzzer: boolean): Promise<void>
  analyze(file: File, seconds: number, signal: AbortSignal): Promise<Job>
  poll(id: string, signal: AbortSignal): Promise<Job>
  cancel(id: string): Promise<void>
  start(device: string, signal: AbortSignal): Promise<Session>
  control(id: string, state: Session['state']): Promise<Session>
  record?(trip: Trip): void
  sample?(time: number): Trip['events']
}
export function validOrigin(value: string) {
  try {
    const u = new URL(value)
    return (
      value === u.origin &&
      (u.protocol === 'https:' ||
        (u.protocol === 'http:' && ['127.0.0.1', 'localhost', '[::1]'].includes(u.hostname)))
    )
  } catch {
    return false
  }
}
export function rest(origin: string): Gateway {
  async function send<T>(
    path: string,
    schema: z.ZodType<T>,
    method = 'GET',
    data?: unknown,
    signal?: AbortSignal,
  ) {
    if (!validOrigin(origin)) throw Error('Invalid API origin')
    const limit = AbortSignal.timeout(data instanceof FormData ? 120000 : 8000)
    const response = await fetch(origin + '/api/v1/' + path, {
      method,
      signal: signal ? AbortSignal.any([signal, limit]) : limit,
      cache: 'no-store',
      redirect: 'error',
      referrerPolicy: 'no-referrer',
      headers:
        data && !(data instanceof FormData) ? { 'Content-Type': 'application/json' } : undefined,
      body: data instanceof FormData ? data : JSON.stringify(data),
    })
    if (!response.ok) throw Error('API request failed')
    return schema.parse(response.status === 204 ? null : await response.json())
  }
  return {
    read: (s) => send('overview', snapshot, 'GET', undefined, s),
    async acknowledge(id) {
      await send('alerts/' + id + '/ack', z.null(), 'POST')
    },
    async configure(address, buzzer) {
      await send('notifications', z.null(), 'PUT', { address, buzzer })
    },
    analyze(file, _, s) {
      const data = new FormData()
      data.append('video', file, 'clip.' + (file.type === 'video/mp4' ? 'mp4' : 'webm'))
      return send('jobs', job, 'POST', data, s)
    },
    poll: (id, s) => send('jobs/' + id, job, 'GET', undefined, s),
    async cancel(id) {
      await send('jobs/' + id, z.null(), 'DELETE')
    },
    start: (device, s) => send('sessions', session, 'POST', { device }, s),
    control: (id, state) => send('sessions/' + id, session, 'PATCH', { state }),
  }
}
