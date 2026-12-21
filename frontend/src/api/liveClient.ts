import { z } from 'zod'
import { ServiceError, validOrigin } from './client'
import {
  liveSessionDetailResponse,
  liveSessionResponse,
  liveStatusResponse,
  type LiveRoutePoint,
} from '../domain/liveContracts'
import { id } from '../domain/contracts'

export function toWsOrigin(httpOrigin: string): string {
  const u = new URL(httpOrigin)
  u.protocol = u.protocol === 'https:' ? 'wss:' : 'ws:'
  return u.origin
}

export function packFramePacket(frameId: number, timestampMs: number, jpegBytes: ArrayBuffer): ArrayBuffer {
  const out = new ArrayBuffer(12 + jpegBytes.byteLength)
  const view = new DataView(out)
  view.setUint32(0, frameId >>> 0, false)
  // Write 64-bit unsigned integer safely using BigInt (matches Python '>IQ')
  view.setBigUint64(4, BigInt(Math.max(0, Math.floor(timestampMs))), false)
  new Uint8Array(out, 12).set(new Uint8Array(jpegBytes))
  return out
}

export function liveApi(origin: string) {
  async function req<T>(
    path: string,
    schema: z.ZodType<T>,
    method = 'GET',
    body?: unknown,
    signal?: AbortSignal,
  ): Promise<T> {
    if (!validOrigin(origin)) throw new ServiceError('unavailable')
    const limit = AbortSignal.timeout(8000)
    let res: Response
    try {
      res = await fetch(origin + '/api/v1/live/' + path, {
        method,
        signal: signal ? AbortSignal.any([signal, limit]) : limit,
        cache: 'no-store',
        redirect: 'error',
        referrerPolicy: 'no-referrer',
        headers: {
          Accept: 'application/json',
          ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}),
        },
        body: body !== undefined ? JSON.stringify(body) : undefined,
      })
    } catch (cause) {
      if (signal?.aborted) throw cause
      throw new ServiceError('unavailable')
    }
    if ([404, 501, 503].includes(res.status)) throw new ServiceError('unavailable')
    if (!res.ok) throw new ServiceError('failed')
    if (res.status === 204) return null as T
    const parsed = schema.safeParse(await res.json())
    if (!parsed.success) throw new ServiceError('failed')
    return parsed.data
  }

  return {
    status: (s?: AbortSignal) => req('status', liveStatusResponse, 'GET', undefined, s),
    createSession: (payload: { title?: string; confThreshold: number }) =>
      req('sessions', liveSessionResponse, 'POST', payload),
    listSessions: (s?: AbortSignal) =>
      req('sessions', z.array(liveSessionResponse), 'GET', undefined, s),
    getSession: (sessionId: string, s?: AbortSignal) =>
      req('sessions/' + id.parse(sessionId), liveSessionDetailResponse, 'GET', undefined, s),
    endSession: (sessionId: string) =>
      req('sessions/' + id.parse(sessionId) + '/end', liveSessionResponse, 'POST'),
    sendGps: (
      sessionId: string,
      sample: LiveRoutePoint & { source: 'receiver' | 'metadata' },
    ) => req('sessions/' + id.parse(sessionId) + '/gps', z.null(), 'POST', sample),
    wsUrl: (sessionId: string) =>
      toWsOrigin(origin) + '/api/v1/live/sessions/' + id.parse(sessionId) + '/ws',
  }
}
