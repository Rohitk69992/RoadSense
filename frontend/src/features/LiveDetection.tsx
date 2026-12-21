import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Camera,
  CameraOff,
  FlipHorizontal2,
  MapPin,
  Play,
  Square,
  Volume2,
  VolumeX,
  Wifi,
  WifiOff,
  Download,
  AlertTriangle,
} from 'lucide-react'
import { useApp } from '../app/state'
import { liveApi, packFramePacket } from '../api/liveClient'
import {
  liveErrorFrame,
  liveFrameResult,
  type LiveDetectionItem,
  type LiveHazardObservation,
  type LiveRoutePoint,
  type LiveStatus,
} from '../domain/liveContracts'
import {
  classifyCameraError,
  isCameraSupported,
  listVideoInputs,
  openCameraStream,
  stopCameraStream,
  type CameraDevice,
} from '../services/camera'
import { useGpsWatch } from '../services/gpsWatch'
import { LiveOverlay } from '../shared/Overlay'
import LiveMap, { observationsToPins } from '../shared/LiveMap'
import { Panel } from '../shared/ui'
import { date } from '../shared/format'

function playChime() {
  try {
    const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext
    if (!AudioCtx) return
    const ctx = new AudioCtx()
    const osc = ctx.createOscillator()
    const gain = ctx.createGain()
    osc.type = 'sine'
    osc.frequency.value = 660
    gain.gain.setValueAtTime(0.08, ctx.currentTime)
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.18)
    osc.connect(gain)
    gain.connect(ctx.destination)
    osc.start()
    osc.stop(ctx.currentTime + 0.2)
    osc.onended = () => {
      void ctx.close()
    }
  } catch {
    // Ignore blocked audio context
  }
}

export default function LiveDetection() {
  const { prefs, update, health } = useApp()
  const api = useMemo(() => (prefs.origin ? liveApi(prefs.origin) : null), [prefs.origin])

  const videoRef = useRef<HTMLVideoElement>(null)
  const canvasRef = useRef<HTMLCanvasElement | null>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const wsRef = useRef<WebSocket | null>(null)
  const sendLoopRef = useRef<number | null>(null)
  const inflightRef = useRef(false)
  const frameIdRef = useRef(0)
  const sessionIdRef = useRef<string | null>(null)
  const lastResultAtRef = useRef<number>(0)
  const alertedIdsRef = useRef<Set<string>>(new Set())
  const processedTimesRef = useRef<number[]>([])

  const [runtimeStatus, setRuntimeStatus] = useState<LiveStatus | null>(null)
  const [runtimeError, setRuntimeError] = useState('')
  const [devices, setDevices] = useState<CameraDevice[]>([])
  const [selectedDevice, setSelectedDevice] = useState<string>('')
  const [mirrored, setMirrored] = useState(false)
  const [audioEnabled, setAudioEnabled] = useState(false)

  const [camState, setCamState] = useState<'idle' | 'starting' | 'active' | 'error'>('idle')
  const [camError, setCamError] = useState('')
  const [wsState, setWsState] = useState<'disconnected' | 'connecting' | 'connected' | 'error'>('disconnected')
  const [sessionActive, setSessionActive] = useState(false)
  const [sessionId, setSessionId] = useState<string | null>(null)
  const [sessionError, setSessionError] = useState('')

  const [frameSize, setFrameSize] = useState<[number, number]>([0, 0])
  const [detections, setDetections] = useState<LiveDetectionItem[]>([])
  const [hazards, setHazards] = useState<LiveHazardObservation[]>([])
  const [route, setRoute] = useState<LiveRoutePoint[]>([])
  const [telemetry, setTelemetry] = useState<{
    inferenceMs: number | null
    latencyMs: number | null
    processedFps: number | null
    droppedFrames: number | null
    frameId: number | null
    executionMode: 'cpu' | 'gpu' | 'unavailable'
    gpsStatus: 'fresh' | 'stale' | 'unavailable'
    trackerActive: boolean
  }>({
    inferenceMs: null,
    latencyMs: null,
    processedFps: null,
    droppedFrames: null,
    frameId: null,
    executionMode: 'unavailable',
    gpsStatus: 'unavailable',
    trackerActive: false,
  })

  const gps = useGpsWatch(15000)

  // Query live runtime readiness (never auto-enables camera)
  const refreshRuntime = useCallback(async () => {
    if (!api) {
      setRuntimeStatus(null)
      setRuntimeError('Connect a FastAPI backend in Settings to enable real-time inference.')
      return
    }
    try {
      const st = await api.status()
      setRuntimeStatus(st)
      setRuntimeError('')
    } catch {
      setRuntimeStatus(null)
      setRuntimeError('Live inference service unreachable or returned an invalid status.')
    }
  }, [api])

  useEffect(() => {
    void refreshRuntime()
  }, [refreshRuntime, health.state])

  // Forward genuine GPS samples to active session (and record route line)
  useEffect(() => {
    if (!gps.point || !sessionActive) return
    setRoute((prev) => {
      const last = prev[prev.length - 1]
      if (last && last.observedAt === gps.point!.observedAt) return prev
      return [...prev.slice(-1999), gps.point!]
    })
    const ws = wsRef.current
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ type: 'gps', sample: { ...gps.point, source: 'receiver' } }))
    } else if (api && sessionIdRef.current) {
      void api.sendGps(sessionIdRef.current, { ...gps.point, source: 'receiver' }).catch(() => {})
    }
  }, [gps.point, sessionActive, api])

  // Update server-side confidence filter when user adjusts threshold
  useEffect(() => {
    const ws = wsRef.current
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ type: 'config', confThreshold: Math.max(0.05, Math.min(0.95, prefs.confidence / 100)) }))
    }
  }, [prefs.confidence])

  // Expire stale bounding boxes if inference pauses for >1.5 s
  useEffect(() => {
    if (!sessionActive) return
    const timer = window.setInterval(() => {
      if (lastResultAtRef.current && Date.now() - lastResultAtRef.current > 1500) {
        setDetections([])
      }
    }, 500)
    return () => window.clearInterval(timer)
  }, [sessionActive])

  const cleanupSession = useCallback(async () => {
    if (sendLoopRef.current !== null) {
      window.clearInterval(sendLoopRef.current)
      sendLoopRef.current = null
    }
    inflightRef.current = false
    if (wsRef.current) {
      try {
        wsRef.current.close(1000, 'Session ended')
      } catch {
        // Ignore close race
      }
      wsRef.current = null
    }
    setWsState('disconnected')
    stopCameraStream(streamRef.current)
    streamRef.current = null
    if (videoRef.current) {
      videoRef.current.srcObject = null
    }
    setCamState('idle')
    setDetections([])
    processedTimesRef.current = []
    lastResultAtRef.current = 0
    const sid = sessionIdRef.current
    sessionIdRef.current = null
    setSessionActive(false)
    if (sid && api) {
      try {
        await api.endSession(sid)
      } catch {
        setSessionError('Local session stopped. Remote end confirmation failed.')
      }
    }
  }, [api])

  // Always release camera & WS on route exit / unmount
  useEffect(() => {
    return () => {
      if (sendLoopRef.current !== null) window.clearInterval(sendLoopRef.current)
      wsRef.current?.close()
      stopCameraStream(streamRef.current)
    }
  }, [])

  const startCamera = useCallback(
    async (deviceId?: string) => {
      setCamError('')
      if (!window.isSecureContext) {
        setCamState('error')
        setCamError('Camera requires a secure context (HTTPS or localhost).')
        return null
      }
      if (!isCameraSupported()) {
        setCamState('error')
        setCamError('Browser MediaDevices API is unavailable.')
        return null
      }
      setCamState('starting')
      stopCameraStream(streamRef.current)
      try {
        const stream = await openCameraStream(deviceId)
        streamRef.current = stream
        const track = stream.getVideoTracks()[0]
        if (track) {
          track.addEventListener('ended', () => {
            setCamState('error')
            setCamError('Camera disconnected.')
            setDetections([])
          })
        }
        if (videoRef.current) {
          videoRef.current.srcObject = stream
          await videoRef.current.play()
          setFrameSize([videoRef.current.videoWidth, videoRef.current.videoHeight])
        }
        setCamState('active')
        const list = await listVideoInputs()
        setDevices(list)
        if (!deviceId && track?.getSettings().deviceId) {
          setSelectedDevice(track.getSettings().deviceId || '')
        }
        return stream
      } catch (err) {
        const info = classifyCameraError(err)
        setCamState('error')
        setCamError(info.message)
        return null
      }
    },
    [],
  )

  const handleStartSession = async () => {
    setSessionError('')
    setCamError('')
    setHazards([])
    setRoute([])
    alertedIdsRef.current.clear()
    processedTimesRef.current = []

    const stream = await startCamera(selectedDevice || undefined)
    if (!stream) return

    if (!api || !runtimeStatus?.runtime.liveStream) {
      setSessionActive(true)
      setWsState('disconnected')
      setSessionError(
        api
          ? runtimeStatus?.runtime.statusReason ||
              'Camera active for local preview. Real-time inference runtime is currently unavailable.'
          : 'Camera active for local preview. Configure a FastAPI origin in Settings for real-time inference.',
      )
      return
    }

    try {
      setWsState('connecting')
      const created = await api.createSession({
        title: `Live session ${new Date().toLocaleTimeString()}`,
        confThreshold: Math.max(0.05, Math.min(0.95, prefs.confidence / 100)),
      })
      const sid = created.session.id
      sessionIdRef.current = sid
      setSessionId(sid)

      const ws = new WebSocket(api.wsUrl(sid))
      ws.binaryType = 'arraybuffer'
      wsRef.current = ws

      ws.onopen = () => {
        setWsState('connected')
        setSessionActive(true)
        if (gps.point) {
          ws.send(JSON.stringify({ type: 'gps', sample: { ...gps.point, source: 'receiver' } }))
        }
        // Bounded frame capture loop (sends only when previous send buffer is clear)
        sendLoopRef.current = window.setInterval(() => {
          const v = videoRef.current
          if (!v || v.readyState < 2 || v.videoWidth < 16 || v.videoHeight < 16) return
          if (ws.readyState !== WebSocket.OPEN || ws.bufferedAmount > 512_000) return
          if (inflightRef.current) return
          if (!canvasRef.current) {
            canvasRef.current = document.createElement('canvas')
          }
          const c = canvasRef.current
          // Cap capture frame width at 640px for responsive CPU/mobile bandwidth
          const scale = Math.min(1, 640 / v.videoWidth)
          const cw = Math.max(32, Math.round(v.videoWidth * scale))
          const ch = Math.max(32, Math.round(v.videoHeight * scale))
          if (c.width !== cw || c.height !== ch) {
            c.width = cw
            c.height = ch
          }
          const ctx = c.getContext('2d')
          if (!ctx) return
          ctx.drawImage(v, 0, 0, cw, ch)
          inflightRef.current = true
          c.toBlob(
            async (blob) => {
              if (!blob || ws.readyState !== WebSocket.OPEN) {
                inflightRef.current = false
                return
              }
              try {
                const buf = await blob.arrayBuffer()
                frameIdRef.current += 1
                ws.send(packFramePacket(frameIdRef.current, Date.now(), buf))
              } finally {
                // Release backpressure slot on server result or short safety timeout
                window.setTimeout(() => {
                  inflightRef.current = false
                }, 80)
              }
            },
            'image/jpeg',
            0.78,
          )
        }, 160)
      }

      ws.onmessage = (evt) => {
        inflightRef.current = false
        let parsedJson: unknown
        try {
          parsedJson = JSON.parse(String(evt.data))
        } catch {
          return
        }
        const errCheck = liveErrorFrame.safeParse(parsedJson)
        if (errCheck.success) {
          setSessionError(`${errCheck.data.code}: ${errCheck.data.message}`)
          return
        }
        const res = liveFrameResult.safeParse(parsedJson)
        if (!res.success) return
        const payload = res.data
        lastResultAtRef.current = Date.now()
        setFrameSize([payload.sourceWidth, payload.sourceHeight])
        setDetections(payload.detections)

        // Genuine sliding-window measured FPS
        const now = performance.now()
        processedTimesRef.current.push(now)
        processedTimesRef.current = processedTimesRef.current.filter((t) => now - t <= 5000)
        const spanSec =
          processedTimesRef.current.length >= 2
            ? (now - processedTimesRef.current[0]) / 1000
            : 0
        const fps = spanSec > 0.2 ? (processedTimesRef.current.length - 1) / spanSec : null

        setTelemetry({
          inferenceMs: payload.inferenceMs,
          latencyMs: payload.latencyMs,
          processedFps: fps !== null ? Number(fps.toFixed(1)) : null,
          droppedFrames: payload.droppedFramesTotal,
          frameId: payload.frameId,
          executionMode: payload.executionMode,
          gpsStatus: payload.gpsStatus,
          trackerActive: payload.trackerActive,
        })

        if (payload.newHazardEvents.length || payload.updatedHazardEvents.length) {
          setHazards((prev) => {
            const byId = new Map(prev.map((h) => [h.id, h]))
            for (const o of [...payload.updatedHazardEvents, ...payload.newHazardEvents]) {
              byId.set(o.id, o)
            }
            return Array.from(byId.values()).sort((a, b) =>
              b.firstSeenAt.localeCompare(a.firstSeenAt),
            )
          })
          // Play optional audio chime once per newly registered deduplicated observation
          if (audioEnabled) {
            for (const o of payload.newHazardEvents) {
              if (!alertedIdsRef.current.has(o.id)) {
                alertedIdsRef.current.add(o.id)
                playChime()
                break
              }
            }
          }
        }
      }

      ws.onerror = () => {
        setWsState('error')
        setSessionError('Inference WebSocket disconnected or rejected.')
      }

      ws.onclose = () => {
        if (sendLoopRef.current !== null) {
          window.clearInterval(sendLoopRef.current)
          sendLoopRef.current = null
        }
        setWsState((prev) => (prev === 'error' ? 'error' : 'disconnected'))
      }
    } catch {
      setWsState('error')
      setSessionError('Unable to create inference session. Camera remains in local preview.')
      setSessionActive(true)
    }
  }

  const pins = useMemo(() => observationsToPins(hazards), [hazards])
  const exportSession = () => {
    const blob = new Blob(
      [
        JSON.stringify(
          {
            version: 1,
            sessionId,
            exportedAt: new Date().toISOString(),
            hazards,
            route,
            note: 'Approximate camera-frame GPS only. Severity unassessed.',
          },
          null,
          2,
        ),
      ],
      { type: 'application/json' },
    )
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `roadsense-live-${sessionId ?? 'local'}.json`
    a.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }

  return (
    <div className="live-workspace stack">
      <div className="live-safety-strip" role="note">
        <AlertTriangle aria-hidden="true" />
        <span>
          Research prototype — driver assistance only. Confidence is model output, not physical
          severity or collision probability. Do not interact while driving.
        </span>
      </div>

      {/* Status Row — Genuine states only */}
      <div className="live-status-bar">
        <div className="status-chip">
          {camState === 'active' ? <Camera className="ok-ico" /> : <CameraOff />}
          <span>Camera</span>
          <b>
            {camState === 'active'
              ? 'Active'
              : camState === 'starting'
                ? 'Requesting…'
                : camState === 'error'
                  ? 'Error'
                  : 'Off'}
          </b>
        </div>
        <div className="status-chip">
          {wsState === 'connected' ? <Wifi className="ok-ico" /> : <WifiOff />}
          <span>Inference</span>
          <b>
            {wsState === 'connected'
              ? `Live (${telemetry.executionMode.toUpperCase()})`
              : runtimeStatus?.runtime.liveStream
                ? `Ready (${runtimeStatus.runtime.executionMode.toUpperCase()})`
                : 'Unavailable'}
          </b>
        </div>
        <div className="status-chip">
          <MapPin className={gps.status === 'active' ? 'ok-ico' : undefined} />
          <span>GPS</span>
          <b>
            {gps.status === 'active'
              ? gps.point?.accuracyMeters != null
                ? `±${Math.round(gps.point.accuracyMeters)} m`
                : 'Active'
              : gps.status === 'stale'
                ? 'Stale'
                : gps.status === 'denied'
                  ? 'Denied'
                  : gps.status === 'unavailable'
                    ? 'Unavailable'
                    : 'Off'}
          </b>
        </div>
        <div className="status-chip">
          <span>Database</span>
          <b>{runtimeStatus?.runtime.database ?? 'Unavailable'}</b>
        </div>
      </div>

      {/* Primary Split Operational Layout */}
      <div className="live-grid">
        <div className="stack">
          <div className="live-viewport">
            <video
              ref={videoRef}
              playsInline
              muted
              autoPlay
              className={mirrored ? 'mirrored' : undefined}
              onLoadedMetadata={(e) =>
                setFrameSize([e.currentTarget.videoWidth, e.currentTarget.videoHeight])
              }
            />
            {camState !== 'active' && (
              <div className="live-placeholder">
                <Camera />
                <p>
                  {camError ||
                    'Camera is off. Start a session to request device camera access.'}
                </p>
              </div>
            )}
            <LiveOverlay
              detections={detections}
              sourceWidth={frameSize[0]}
              sourceHeight={frameSize[1]}
              mirrored={mirrored}
              minConfidence={prefs.confidence}
            />
          </div>

          {/* Controls */}
          <div className="live-controls">
            {!sessionActive ? (
              <button className="btn primary" onClick={() => void handleStartSession()}>
                <Play /> Start session
              </button>
            ) : (
              <button className="btn" onClick={() => void cleanupSession()}>
                <Square /> Stop session
              </button>
            )}
            <button
              className="btn"
              onClick={() => (gps.status === 'active' || gps.status === 'requesting' ? gps.stop() : gps.start())}
            >
              <MapPin />
              {gps.status === 'active' || gps.status === 'requesting' ? 'Stop GPS' : 'Enable GPS'}
            </button>
            <select
              aria-label="Camera source"
              value={selectedDevice}
              onChange={(e) => {
                const next = e.target.value
                setSelectedDevice(next)
                if (camState === 'active') void startCamera(next)
              }}
            >
              <option value="">Default camera (rear preferred)</option>
              {devices.map((d) => (
                <option key={d.deviceId} value={d.deviceId}>
                  {d.label}
                </option>
              ))}
            </select>
            <button
              className="icon"
              aria-label="Mirror camera preview"
              aria-pressed={mirrored}
              onClick={() => setMirrored((m) => !m)}
            >
              <FlipHorizontal2 />
            </button>
            <button
              className="icon"
              aria-label="Toggle audio alert chime"
              aria-pressed={audioEnabled}
              onClick={() => setAudioEnabled((a) => !a)}
            >
              {audioEnabled ? <Volume2 /> : <VolumeX />}
            </button>
          </div>

          <label className="field live-threshold">
            Confidence filter · {prefs.confidence}%
            <input
              type="range"
              min="0"
              max="95"
              value={prefs.confidence}
              onChange={(e) => update({ confidence: Number(e.target.value) })}
            />
          </label>

          {(runtimeError || sessionError || camError || gps.status === 'denied' || gps.status === 'stale') && (
            <div className="stack">
              {runtimeError && (
                <p className="banner" role="status">
                  {runtimeError}{' '}
                  <Link className="text-link" to="/settings">
                    Settings
                  </Link>
                </p>
              )}
              {sessionError && <p className="banner" role="alert">{sessionError}</p>}
              {camError && <p className="banner" role="alert">{camError}</p>}
              {(gps.status === 'denied' || gps.status === 'stale') && (
                <p className="banner" role="status">{gps.message}</p>
              )}
            </div>
          )}

          {/* Measured Performance Telemetry */}
          <Panel title="Measured telemetry">
            <div className="telemetry-grid">
              <div>
                <span>Inference time</span>
                <b>{telemetry.inferenceMs != null ? `${telemetry.inferenceMs} ms` : 'Unavailable'}</b>
              </div>
              <div>
                <span>End-to-end latency</span>
                <b>{telemetry.latencyMs != null ? `${telemetry.latencyMs} ms` : 'Unavailable'}</b>
              </div>
              <div>
                <span>Processed rate</span>
                <b>{telemetry.processedFps != null ? `${telemetry.processedFps} FPS` : 'Unavailable'}</b>
              </div>
              <div>
                <span>Dropped frames</span>
                <b>{telemetry.droppedFrames != null ? String(telemetry.droppedFrames) : 'Unavailable'}</b>
              </div>
              <div>
                <span>Tracking</span>
                <b>{telemetry.trackerActive ? 'Active' : 'Inactive'}</b>
              </div>
              <div>
                <span>Latest frame</span>
                <b>{telemetry.frameId != null ? `#${telemetry.frameId}` : '—'}</b>
              </div>
              <div>
                <span>Speed</span>
                <b>
                  {gps.point?.speedMps != null
                    ? `${(gps.point.speedMps * 3.6).toFixed(1)} km/h`
                    : 'Unavailable'}
                </b>
              </div>
              <div>
                <span>Heading</span>
                <b>{gps.point?.headingDeg != null ? `${Math.round(gps.point.headingDeg)}°` : 'Unavailable'}</b>
              </div>
            </div>
          </Panel>
        </div>

        {/* Right column: Live Map + Real Hazard Observations */}
        <div className="stack">
          <Panel title="Live geospatial map">
            <div className="map-sheet live-map-sheet">
              <LiveMap
                pins={pins}
                route={route}
                userPoint={gps.point}
                emptyMessage="Enable GPS or record approximate observations to display the map."
              />
            </div>
            <p className="map-footnote">
              Observations mark the approximate camera-frame GPS position at capture time, not
              calibrated pothole coordinates.
            </p>
          </Panel>

          <Panel
            title={`Observations (${hazards.length})`}
            action={
              hazards.length > 0 ? (
                <button className="btn" onClick={exportSession}>
                  <Download /> Export JSON
                </button>
              ) : undefined
            }
          >
            {hazards.length === 0 ? (
              <p className="empty" role="status">
                No confirmed hazard observations recorded in this session.
              </p>
            ) : (
              <div className="scroll-list">
                {hazards.map((h) => (
                  <div className="obs-row" key={h.id}>
                    <div>
                      <b>
                        {h.className}
                        {h.trackId ? ` · #${h.trackId.split('-').pop()}` : ''}
                      </b>
                      <small>{date(h.firstSeenAt)} · {h.hitCount} hits</small>
                      <small>
                        {h.locationStatus === 'approximate' && h.gps
                          ? `Approx GPS ${h.gps.lat.toFixed(5)}, ${h.gps.lng.toFixed(5)}${
                              h.locationUncertaintyMeters != null
                                ? ` (±${Math.round(h.locationUncertaintyMeters)} m)`
                                : ''
                            }`
                          : 'Unmapped (GPS unavailable)'}
                      </small>
                    </div>
                    <div className="obs-meta">
                      <b>{(h.maxConfidence * 100).toFixed(1)}%</b>
                      <small>Severity: unassessed</small>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Panel>
        </div>
      </div>
    </div>
  )
}
