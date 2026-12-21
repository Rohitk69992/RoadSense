import { hosted, expired } from './session'
import { z } from 'zod'
import {
  health,
  job,
  overview,
  settings,
  settingsReceipt,
  notificationChange,
  id,
} from '../domain/contracts'
export type Failure = 'unavailable' | 'failed' | 'stale'
export class ServiceError extends Error {
  readonly kind: Failure
  constructor(kind: Failure) {
    super(kind)
    this.kind = kind
  }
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
export const expiresMs = 60_000
export function isFresh(asOf: string, now = Date.now()) {
  const age = now - Date.parse(asOf)
  return age >= -5000 && age < expiresMs
}
export function rest(origin: string) {
  async function send<T>(
    path: string,
    schema: z.ZodType<T>,
    method = 'GET',
    data?: unknown,
    signal?: AbortSignal,
  ) {
    if (!validOrigin(origin)) throw new ServiceError('unavailable')
    const limit = AbortSignal.timeout(data instanceof FormData ? 120000 : 8000)
    let response: Response
    try {
      response = await fetch(origin + '/api/v1/' + path, {
        method,
        signal: signal ? AbortSignal.any([signal, limit]) : limit,
        cache: 'no-store',
        redirect: 'error',
        referrerPolicy: 'no-referrer',
        headers: {
          Accept: 'application/json',
          ...(hosted
            ? {
                'X-RoadSense': '1',
                ...(data instanceof FormData ? { 'Idempotency-Key': crypto.randomUUID() } : {}),
              }
            : {}),
          ...(data && !(data instanceof FormData) ? { 'Content-Type': 'application/json' } : {}),
        },
        body: data instanceof FormData ? data : JSON.stringify(data),
      })
    } catch (cause) {
      if (signal?.aborted) throw cause
      throw new ServiceError('unavailable')
    }
    if (hosted && response.status === 401) expired()
    if ([404, 501, 503].includes(response.status)) throw new ServiceError('unavailable')
    if (!response.ok) throw new ServiceError('failed')
    if (
      response.status !== 204 &&
      !response.headers.get('content-type')?.includes('application/json')
    )
      throw new ServiceError('failed')
    const parsed = schema.safeParse(response.status === 204 ? null : await response.json())
    if (!parsed.success) throw new ServiceError('failed')
    const value = parsed.data
    if (
      value &&
      typeof value === 'object' &&
      'asOf' in value &&
      typeof value.asOf === 'string' &&
      !isFresh(value.asOf)
    )
      throw new ServiceError('stale')
    return value
  }
  return {
    health: (s: AbortSignal) => send('health', health, 'GET', undefined, s),
    overview: (s: AbortSignal) => send('overview', overview, 'GET', undefined, s),
    settings: (s: AbortSignal) => send('settings', settings, 'GET', undefined, s),
    async acknowledge(alertId: string) {
      await send('alerts/' + id.parse(alertId) + '/ack', z.null(), 'POST')
    },
    configure: (change: z.infer<typeof notificationChange>) =>
      send('settings/notifications', settingsReceipt, 'PATCH', notificationChange.parse(change)),
    analyze(file: File, s: AbortSignal) {
      const data = new FormData()
      data.append('video', file, 'clip.' + (file.type === 'video/mp4' ? 'mp4' : 'webm'))
      return send('jobs', job, 'POST', data, s)
    },
    async poll(jobId: string, s: AbortSignal) {
      const value = await send('jobs/' + id.parse(jobId), job, 'GET', undefined, s)
      if (value.id !== jobId) throw new ServiceError('failed')
      return value
    },
    async cancel(jobId: string) {
      await send('jobs/' + id.parse(jobId), z.null(), 'DELETE')
    },
  }
}
export type Gateway = ReturnType<typeof rest>
