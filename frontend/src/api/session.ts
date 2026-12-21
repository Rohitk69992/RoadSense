import { z } from 'zod'
export const hosted = !!document.querySelector('meta[name="rs-integrated"]')
export const identity = z.object({
  email: z.email(),
  workspace: z.literal('/private').nullable(),
  smtp: z.boolean(),
})
export class RequestError extends Error {
  constructor(readonlyStatus: number, message: string) {
    super(message)
    this.status = readonlyStatus
  }
  status: number
}
export function expired() {
  window.dispatchEvent(new Event('session-ended'))
}
export async function call(path: string, method = 'GET', body?: unknown, signal?: AbortSignal) {
  const binary = body instanceof Blob
  const limit = AbortSignal.timeout(10000)
  const res = await fetch('/api/v1/' + path, {
    method,
    cache: 'no-store',
    redirect: 'error',
    signal: signal ? AbortSignal.any([signal, limit]) : limit,
    headers: {
      'X-RoadSense': '1',
      ...(body ? { 'Content-Type': binary ? 'image/jpeg' : 'application/json' } : {}),
    },
    body: binary ? body : JSON.stringify(body),
  })
  const data = res.status === 204 ? null : await res.json()
  if (!res.ok) {
    if (res.status === 401 && !path.startsWith('auth/')) expired()
    throw new RequestError(res.status, data.error ?? 'Request failed')
  }
  return data
}
