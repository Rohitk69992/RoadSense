import { useEffect, useRef, useState } from 'react'
import { z } from 'zod'
import { call, RequestError } from '../api/session'
import { useApp } from '../app/state'
import { box, id, ratio, timestamp, type Point } from '../domain/contracts'
import Geo from '../shared/Geo'
import { Panel } from '../shared/ui'
import '../styles/live.css'

const result = z.object({
  source: id,
  seq: z.number(),
  at: timestamp,
  ms: z.number(),
  width: z.number(),
  height: z.number(),
  alert: id.nullable(),
  detections: z.array(z.object({ box, confidence: ratio })),
})
const session = z.object({ id, fps: z.number().positive(), maxAge: z.number().positive() })
export default function Live() {
  const { prefs, api, overview, refresh, health } = useApp()
  const video = useRef<HTMLVideoElement>(null)
  const canvas = useRef<HTMLCanvasElement>(null)
  const controller = useRef<AbortController | null>(null)
  const [devices, list] = useState<MediaDeviceInfo[]>([])
  const [device, select] = useState('')
  const [state, set] = useState('Camera off')
  const [stats, report] = useState('')
  const [trip, selectTrip] = useState<string | null>()
  const [gps, allow] = useState(false)
  const [fix, locate] = useState<Point>()
  const [notice, warn] = useState('')
  const [active, mark] = useState(false)
  const [alert, advise] = useState('')
  const [browser, notify] = useState(false)
  useEffect(() => {
    const cancel = new AbortController()
    call('trips/active', 'GET', undefined, cancel.signal)
      .then((v) => selectTrip(v?.id ?? null))
      .catch(() => warn('Trip status unavailable'))
    const hide = () => {
      if (document.hidden) controller.current?.abort()
    }
    document.addEventListener('visibilitychange', hide)
    return () => {
      cancel.abort()
      controller.current?.abort()
      document.removeEventListener('visibilitychange', hide)
    }
  }, [])
  async function toggleTrip() {
    try {
      if (trip) {
        await call('trips/' + trip + '/end', 'POST')
        selectTrip(null)
      } else selectTrip((await call('trips', 'POST')).id)
      refresh()
    } catch {
      warn('Trip could not be updated. Reload to recover its current status.')
    }
  }
  async function begin() {
    if (controller.current) return
    if (!navigator.mediaDevices?.getUserMedia) {
      set('Camera unavailable. Use HTTPS or localhost.')
      return
    }
    const control = new AbortController()
    controller.current = control
    const signal = control.signal
    mark(true)
    warn('')
    set('Waiting for camera permission…')
    let stream: MediaStream | undefined,
      watch: number | undefined,
      sid: string | undefined,
      audio: AudioContext | undefined
    let reason = 'Camera off'
    const release = () => {
      stream?.getTracks().forEach((t) => t.stop())
      if (watch !== undefined) navigator.geolocation.clearWatch(watch)
      if (audio && audio.state !== 'closed') void audio.close()
      if (sid)
        void call('live/' + sid, 'DELETE').catch(() =>
          warn('Session will expire after the heartbeat timeout.'),
        )
      if (video.current) video.current.srcObject = null
      if (canvas.current) canvas.current.width = 0
      locate(undefined)
      report('')
      advise('')
    }
    signal.addEventListener('abort', release, { once: true })
    try {
      if (window.AudioContext) {
        audio = new AudioContext()
        void audio.resume().catch(() => warn('Sound unavailable'))
      }
      stream = await navigator.mediaDevices.getUserMedia({
        video: device
          ? { deviceId: { exact: device } }
          : { facingMode: { ideal: 'environment' }, width: { ideal: 960 } },
        audio: false,
      })
      if (signal.aborted) {
        stream.getTracks().forEach((t) => t.stop())
        return
      }
      const track = stream.getVideoTracks()[0]
      track.onended = () => {
        reason = 'Camera disconnected. Reconnect and start again.'
        control.abort()
      }
      const v = video.current!
      v.srcObject = stream
      await v.play()
      const available = (await navigator.mediaDevices.enumerateDevices()).filter(
        (d) => d.kind === 'videoinput',
      )
      list(available)
      select(track.getSettings().deviceId ?? '')
      const settings = await api.settings(signal)
      const info = session.parse(await call('live', 'POST', undefined, signal))
      sid = info.id
      if (gps && navigator.geolocation) {
        const url = 'live/' + sid + '/location'
        await call(url + '?enabled=true', 'PUT', undefined, signal)
        let last = 0
        watch = navigator.geolocation.watchPosition(
          (p) => {
            if (signal.aborted || Date.now() - last < 2000 || Date.now() - p.timestamp > 10000)
              return
            last = Date.now()
            const { latitude: lat, longitude: lng, accuracy } = p.coords
            const observed = new Date(p.timestamp).toISOString()
            locate({
              lat,
              lng,
              accuracyMeters: accuracy,
              source: 'receiver',
              verified: false,
              observedAt: observed,
            })
            call(url, 'POST', { lat, lng, accuracy, observed }, signal).catch(() =>
              warn('Location sample could not be saved.'),
            )
          },
          () => {
            locate(undefined)
            warn('Location unavailable or denied. Detection continues without GPS.')
          },
          { enableHighAccuracy: true, timeout: 10000, maximumAge: 1500 },
        )
      }
      const src = document.createElement('canvas')
      const draw = src.getContext('2d')!
      let seq = 0,
        retries = 0,
        shown = 0
      const started = performance.now()
      while (!signal.aborted) {
        if (track.readyState !== 'live' || v.readyState < 2) throw Error('Camera disconnected')
        const start = performance.now()
        const scale = Math.min(1, 960 / Math.max(v.videoWidth, v.videoHeight))
        const w = (src.width = Math.round(v.videoWidth * scale))
        const h = (src.height = Math.round(v.videoHeight * scale))
        draw.drawImage(v, 0, 0, w, h)
        const stamp = new Date().toISOString()
        const blob = await new Promise<Blob | null>((resolve) =>
          src.toBlob(resolve, 'image/jpeg', 0.85),
        )
        if (!blob) throw Error('Frame capture failed')
        let response: z.infer<typeof result>
        try {
          response = result.parse(
            await call(
              'live/' + sid + '/frame?' + new URLSearchParams({ seq: String(++seq), stamp }),
              'POST',
              blob,
              signal,
            ),
          )
          retries = 0
        } catch (e) {
          if (signal.aborted) return
          if (
            ++retries > 3 ||
            (e instanceof RequestError && [401, 404, 413, 422].includes(e.status))
          )
            throw e
          set('Reconnecting…')
          if (canvas.current) canvas.current.width = 0
          advise('')
          report('')
          await new Promise((r) => setTimeout(r, 500 * retries))
          continue
        }
        if (signal.aborted) return
        if (
          response.seq !== seq ||
          response.source !== sid ||
          response.width !== w ||
          response.height !== h ||
          Date.parse(response.at) !== Date.parse(stamp)
        )
          throw Error('Frame mismatch')
        if (performance.now() - start > info.maxAge * 1000) {
          set('Stale frame dropped')
          continue
        }
        const dest = canvas.current!
        dest.width = w
        dest.height = h
        const ctx = dest.getContext('2d')!
        ctx.drawImage(src, 0, 0)
        ctx.lineWidth = 3
        ctx.strokeStyle = '#f8f359'
        ctx.font = 'bold 16px system-ui'
        for (const { box: b, confidence } of response.detections) {
          if (confidence * 100 < prefs.confidence) continue
          ctx.strokeRect(b.x * w, b.y * h, b.w * w, b.h * h)
          const text = 'Pothole ' + (confidence * 100).toFixed(1) + '%'
          const x = Math.max(0, Math.min(w - 150, b.x * w)),
            y = Math.max(22, b.y * h)
          ctx.fillStyle = '#10191e'
          ctx.fillRect(x, y - 22, 150, 22)
          ctx.fillStyle = '#f8f359'
          ctx.fillText(text, x + 4, y - 5)
        }
        const elapsed = performance.now() - start
        set('Streaming')
        report(
          'Frame ' +
            seq +
            ' · ' +
            Math.round(response.ms) +
            ' ms inference · ' +
            Math.round(elapsed) +
            ' ms total · ' +
            ((++shown * 1000) / (performance.now() - started)).toFixed(1) +
            ' FPS',
        )
        advise(
          response.detections.length
            ? 'Possible pothole · ' +
                response.detections.map((d) => (100 * d.confidence).toFixed(1) + '%').join(', ')
            : '',
        )
        if (response.alert) {
          refresh()
          if (settings.notifications?.buzzer && audio?.state === 'running') {
            const osc = audio.createOscillator(),
              gain = audio.createGain()
            gain.gain.value = 0.06
            osc.connect(gain).connect(audio.destination)
            osc.start()
            osc.stop(audio.currentTime + 0.18)
          }
          if (browser && Notification.permission === 'granted') {
            try {
              new Notification('RoadSense', {
                body: 'Persistent pothole observation',
                tag: response.alert,
              })
            } catch {
              warn('Browser notification unavailable')
            }
          }
        }
        await new Promise((r) => setTimeout(r, Math.max(0, 1000 / info.fps - elapsed)))
      }
    } catch (e) {
      if (!signal.aborted)
        reason =
          e instanceof DOMException && e.name === 'NotAllowedError'
            ? 'Camera permission denied. Allow access and try again.'
            : e instanceof RequestError
              ? e.message
              : 'Stream interrupted. Check camera and connection, then retry.'
    } finally {
      control.abort()
      controller.current = null
      mark(false)
      set(reason)
      refresh()
    }
  }
  return (
    <div className="stack live-view">
      <p>
        Advisory only. Set up while parked. Frames are processed without saving footage. Distance,
        depth and physical severity are unknown.
      </p>
      <div className="columns">
        <Panel title={state}>
          <div className="pad stack">
            <video ref={video} muted playsInline hidden />
            <canvas hidden={!active} ref={canvas} aria-label="Analyzed camera frame" />
            <strong role="status">{alert}</strong>
            <p>{stats}</p>
            <div className="row">
              {active ? (
                <button className="btn" onClick={() => controller.current?.abort()}>
                  Stop camera
                </button>
              ) : (
                <button
                  className="btn primary"
                  disabled={!health.data?.processingRef}
                  onClick={begin}
                >
                  Start camera
                </button>
              )}
              <button className="btn" disabled={active || trip === undefined} onClick={toggleTrip}>
                {trip ? 'End trip' : 'Start trip'}
              </button>
            </div>
            {!health.data?.processingRef && <p>Detection service unavailable</p>}
            {notice && <p role="alert">{notice}</p>}
          </div>
        </Panel>
        <Panel title="Capture settings">
          <div className="pad stack">
            {devices.length > 0 ? (
              <label className="field">
                Camera
                <select value={device} disabled={active} onChange={(e) => select(e.target.value)}>
                  {devices.map((d, i) => (
                    <option key={d.deviceId} value={d.deviceId}>
                      {d.label || 'Camera ' + (i + 1)}
                    </option>
                  ))}
                </select>
              </label>
            ) : (
              <p>After permission, stop to switch cameras.</p>
            )}
            <label>
              <input
                type="checkbox"
                disabled={active || !navigator.geolocation}
                checked={gps}
                onChange={(e) => allow(e.target.checked)}
              />{' '}
              Record device location during capture
            </label>
            <p>
              Stop the camera to stop location access. Start a trip first to group and export
              observations.
            </p>
            {'Notification' in window && (
              <button
                disabled={active}
                className="btn"
                onClick={async () => {
                  if (browser) {
                    notify(false)
                    return
                  }
                  if ((await Notification.requestPermission()) === 'granted') notify(true)
                  else warn('Browser notifications denied')
                }}
              >
                {browser ? 'Disable' : 'Enable'} browser alerts
              </button>
            )}
            {fix && (
              <p>
                Observer · {fix.lat.toFixed(5)}, {fix.lng.toFixed(5)} · ±
                {Math.round(fix.accuracyMeters ?? 0)} m
              </p>
            )}
          </div>
        </Panel>
      </div>
      {fix && (
        <Panel title="Device position · exact hazard location unknown">
          <Geo center={fix} events={overview.data?.events ?? []} />
        </Panel>
      )}
    </div>
  )
}
