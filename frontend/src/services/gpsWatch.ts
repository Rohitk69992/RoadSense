import { useCallback, useEffect, useRef, useState } from 'react'
import type { LiveRoutePoint } from '../domain/liveContracts'

export type GpsWatchStatus =
  | 'idle'
  | 'requesting'
  | 'active'
  | 'stale'
  | 'denied'
  | 'unavailable'
  | 'error'

export function useGpsWatch(maxAgeMs = 15000) {
  const [status, setStatus] = useState<GpsWatchStatus>('idle')
  const [point, setPoint] = useState<LiveRoutePoint | null>(null)
  const [message, setMessage] = useState('GPS not started')
  const watchIdRef = useRef<number | null>(null)

  const stop = useCallback(() => {
    if (watchIdRef.current !== null && typeof navigator !== 'undefined' && navigator.geolocation) {
      navigator.geolocation.clearWatch(watchIdRef.current)
      watchIdRef.current = null
    }
    setStatus('idle')
    setMessage('GPS stopped')
  }, [])

  const start = useCallback(() => {
    if (typeof navigator === 'undefined' || !navigator.geolocation) {
      setStatus('unavailable')
      setMessage('Browser geolocation unavailable')
      return
    }
    if (!window.isSecureContext) {
      setStatus('unavailable')
      setMessage('Location requires HTTPS or localhost')
      return
    }
    if (watchIdRef.current !== null) return
    setStatus('requesting')
    setMessage('Requesting location permission…')
    watchIdRef.current = navigator.geolocation.watchPosition(
      (pos) => {
        const c = pos.coords
        const next: LiveRoutePoint = {
          lat: c.latitude,
          lng: c.longitude,
          accuracyMeters: Number.isFinite(c.accuracy) && c.accuracy >= 0 ? c.accuracy : null,
          speedMps: c.speed !== null && Number.isFinite(c.speed) && c.speed >= 0 ? c.speed : null,
          headingDeg:
            c.heading !== null && Number.isFinite(c.heading) && c.heading >= 0 && c.heading <= 360
              ? c.heading
              : null,
          observedAt: new Date(pos.timestamp).toISOString(),
        }
        setPoint(next)
        setStatus('active')
        setMessage(
          next.accuracyMeters != null
            ? `GPS active (±${Math.round(next.accuracyMeters)} m)`
            : 'GPS active (accuracy unavailable)',
        )
      },
      (err) => {
        if (err.code === 1) {
          setStatus('denied')
          setMessage('Location permission denied. Camera detection can still run unmapped.')
          if (watchIdRef.current !== null) {
            navigator.geolocation.clearWatch(watchIdRef.current)
            watchIdRef.current = null
          }
        } else if (err.code === 2) {
          setStatus('unavailable')
          setMessage('Position unavailable from device receiver')
        } else {
          setStatus('error')
          setMessage('GPS request timed out')
        }
      },
      { enableHighAccuracy: true, maximumAge: 3000, timeout: 10000 },
    )
  }, [])

  // Freshness monitor: explicitly mark GPS stale if receiver stops updating
  useEffect(() => {
    if (status !== 'active' || !point) return
    const timer = window.setInterval(() => {
      const age = Date.now() - Date.parse(point.observedAt)
      if (age > maxAgeMs) {
        setStatus('stale')
        setMessage('Last GPS reading is stale (>15s old)')
      }
    }, 3000)
    return () => window.clearInterval(timer)
  }, [status, point, maxAgeMs])

  useEffect(() => stop, [stop])

  return { status, point, message, start, stop }
}
