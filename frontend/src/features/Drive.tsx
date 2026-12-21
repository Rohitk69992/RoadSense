import { useRef, useState, useEffect, useCallback } from 'react'
import {
  Maximize,
  Pause,
  Play,
  Square,
  Volume2,
  VolumeX,
  VideoOff,
  TriangleAlert,
} from 'lucide-react'
import { useApp } from '../app/state'
import { openCamera, release } from '../services/camera'
import { beep } from '../services/audio'
import { subscribe } from '../api/stream'
import { CameraSelect } from '../shared/CameraSelect'
import { Overlay } from '../shared/Overlay'
import { clock, EventRow, Panel } from '../shared/ui'
import type { EventData, Frame } from '../domain/contracts'

type Phase = 'idle' | 'starting' | 'running' | 'paused'
export default function Drive() {
  const { prefs, api, update, data, refresh } = useApp()
  const [source, choose] = useState(prefs.sim ? 'test' : 'camera')
  const [phase, set] = useState<Phase>('idle')
  const [error, fail] = useState('')
  const [changing, change] = useState(false)
  const [connection, status] = useState('')
  const [frame, show] = useState<Frame | null>(null)
  const [history, log] = useState<EventData[]>([])
  const [seconds, tick] = useState(0)
  const [dimensions, resize] = useState([0, 0])
  const video = useRef<HTMLVideoElement>(null),
    stage = useRef<HTMLDivElement>(null)
  const camera = useRef<MediaStream | null>(null),
    abort = useRef<AbortController | null>(null)
  const audio = useRef<AudioContext | null>(null)
  const id = useRef(''),
    started = useRef(0),
    elapsed = useRef(0),
    base = useRef(0)
  const running = phase === 'running',
    idle = phase === 'idle',
    test = source === 'test',
    remote = source === 'server'
  const dispose = useCallback(() => {
    if (video.current) {
      video.current.srcObject = null
      video.current.removeAttribute('src')
      video.current.load()
    }
    abort.current?.abort()
    abort.current = null
    release(camera.current)
    camera.current = null
    void audio.current?.close()
    audio.current = null
    if (id.current)
      void api
        .control(id.current, 'stopped')
        .catch(() => fail('Remote stop unconfirmed. Local playback ended.'))
    id.current = ''
  }, [api])
  useEffect(() => {
    const hide = () => {
      dispose()
      set('idle')
      show(null)
      status('')
    }
    window.addEventListener('pagehide', hide)
    return () => {
      window.removeEventListener('pagehide', hide)
      dispose()
    }
  }, [dispose])
  function prepareSound() {
    if (!window.AudioContext) {
      fail('Audio unavailable.')
      return
    }
    if (!audio.current) audio.current = new AudioContext()
    void audio.current?.resume().catch(() => fail('Audio unavailable.'))
  }
  async function start() {
    fail('')
    set('starting')
    log([])
    tick(0)
    elapsed.current = 0
    const controller = new AbortController()
    abort.current = controller
    try {
      if (prefs.audio) prepareSound()
      if (source === 'camera') {
        const stream = await openCamera(prefs.device)
        if (controller.signal.aborted) {
          release(stream)
          return
        }
        camera.current = stream
        stream.getVideoTracks()[0].onended = () => {
          if (!controller.signal.aborted) {
            dispose()
            fail('Camera disconnected. Reconnect to restart.')
            set('idle')
          }
        }
        video.current!.srcObject = stream
        await video.current!.play()
      } else {
        const session = await api.start(source, controller.signal)
        if (controller.signal.aborted) {
          void api.control(session.id, 'stopped').catch(() => {})
          return
        }
        id.current = session.id
        if (remote) {
          video.current!.src = prefs.origin + '/api/v1/sessions/' + session.id + '/preview'
          await video.current!.play()
        }
      }
      if (controller.signal.aborted) return
      started.current = Date.now()
      base.current = performance.now()
      set('running')
    } catch (e) {
      if (controller.signal.aborted) return
      dispose()
      set('idle')
      fail(
        e instanceof Error && e.message.startsWith('Camera')
          ? e.message
          : 'Unable to start the selected video source.',
      )
    }
  }
  function stop() {
    if (test && id.current) {
      api.record?.({
        title: 'Simulated drive',
        id: id.current,
        started: new Date(started.current).toISOString(),
        seconds,
        km: null,
        events: history,
      })
      refresh()
    }
    dispose()
    set('idle')
    show(null)
    status('')
  }
  async function pause() {
    const token = abort.current
    change(true)
    try {
      if (remote) await api.control(id.current, running ? 'paused' : 'running')
      if (token?.signal.aborted) return
      camera.current?.getVideoTracks().forEach((t) => {
        t.enabled = !running
      })
      if (running) {
        elapsed.current = seconds
        video.current?.pause()
        set('paused')
        show(null)
      } else {
        if (!test) await video.current?.play()
        if (token?.signal.aborted) return
        base.current = performance.now()
        set('running')
      }
    } catch {
      if (!token?.signal.aborted) {
        stop()
        fail('Session interrupted. Start again to reconnect.')
      }
    } finally {
      change(false)
    }
  }
  useEffect(() => {
    if (!running) return
    let latest: Frame | null = null,
      dirty = false
    const unsub = remote
      ? subscribe(
          prefs.origin,
          id.current,
          (f) => {
            latest = f
            dirty = true
          },
          status,
        )
      : undefined
    let last = -1
    const timer = window.setInterval(() => {
      const time = elapsed.current + (performance.now() - base.current) / 1000
      if (Math.floor(time) !== last) {
        last = Math.floor(time)
        tick(last)
        if (test) {
          latest = {
            version: 1,
            at: new Date().toISOString(),
            sessionId: id.current,
            fps: 0,
            latency: 0,
            events: api.sample?.(last) ?? [],
          }
          dirty = true
        }
      }
      if (!dirty) return
      dirty = false
      const events = (latest?.events ?? [])
        .map((e) => (test ? { ...e, id: id.current + '-' + e.id } : e))
        .filter((e) => e.confidence * 100 >= prefs.confidence)
      show(latest ? { ...latest, events } : null)
      if (events.length) {
        const tripId = id.current
        log((prev) => {
          const fresh = events
            .filter((e) => !prev.some((p) => p.id === e.id))
            .map((e) => ({ ...e, tripId }))
          return fresh.length ? [...fresh, ...prev].slice(0, 100) : prev
        })
      }
    }, 100)
    return () => {
      clearInterval(timer)
      unsub?.()
    }
  }, [running, test, remote, api, prefs.confidence, prefs.origin])
  const hazard =
    frame?.events.find((e) => e.risk.level === 'High') ??
    frame?.events.find((e) => e.risk.level === 'Medium') ??
    frame?.events[0]
  const warningId = hazard?.id
  useEffect(() => {
    if (warningId && prefs.audio && audio.current) beep(audio.current)
  }, [warningId, prefs.audio])
  return (
    <div className="stack">
      <div className="row">
        <label className="field">
          Video source
          <select
            value={source}
            disabled={!idle}
            onChange={(e) => {
              choose(e.target.value)
              fail('')
              log([])
            }}
          >
            {prefs.sim && <option value="test">Simulated road</option>}
            <option value="camera">Browser camera</option>
            {!prefs.sim && (
              <option disabled={!data?.health.stream} value="server">
                Server camera
              </option>
            )}
          </select>
        </label>
        {source === 'camera' && <CameraSelect disabled={!idle} />}
        <p className="muted">
          {test
            ? 'Synthetic scene and detections'
            : remote
              ? 'Service-managed video and detections'
              : 'Local preview only · No inference or recording'}
        </p>
      </div>
      <div className="stage" ref={stage}>
        <div className="viewport">
          {test ? (
            <div className="road">{hazard && <i />}</div>
          ) : (
            <video
              playsInline
              muted
              ref={video}
              onEnded={() => {
                if (remote && id.current) {
                  stop()
                  fail('Preview ended.')
                }
              }}
              onResize={(e) => resize([e.currentTarget.videoWidth, e.currentTarget.videoHeight])}
              onError={() => {
                if (remote && id.current) {
                  stop()
                  fail('Preview disconnected.')
                }
              }}
            />
          )}
          {(idle || phase === 'starting' || phase === 'paused') && (
            <div className="curtain">
              {!test && <VideoOff />}
              {phase === 'paused'
                ? 'Drive paused'
                : idle
                  ? test
                    ? 'Simulation ready'
                    : 'Camera off'
                  : 'Connecting…'}
            </div>
          )}
          {running && prefs.visual && (
            <Overlay
              events={frame?.events ?? []}
              w={test ? 16 : dimensions[0]}
              h={test ? 9 : dimensions[1]}
            />
          )}
          <div className="hud">
            <span>
              {test
                ? 'SIMULATION'
                : remote
                  ? phase === 'paused'
                    ? 'Paused'
                    : connection || 'Server'
                  : 'LOCAL ONLY'}
            </span>
            <time>{clock(seconds)}</time>
          </div>
          {running && hazard && prefs.visual && (
            <strong className={'warning ' + hazard.risk.level} role="alert">
              <TriangleAlert />
              {hazard.risk.level} risk · Pothole ahead
            </strong>
          )}
        </div>
        <div className="controls">
          {idle ? (
            <button
              className="btn primary"
              disabled={remote && !data?.health.stream}
              onClick={start}
            >
              <Play />
              Start drive
            </button>
          ) : (
            <>
              {phase !== 'starting' && (
                <button className="btn ghost" disabled={changing} onClick={pause}>
                  {running ? (
                    <>
                      <Pause />
                      Pause
                    </>
                  ) : (
                    <>
                      <Play />
                      Resume
                    </>
                  )}
                </button>
              )}
              <button className="btn ghost" onClick={stop}>
                <Square />
                Stop
              </button>
            </>
          )}
          <span className="telemetry">
            {remote && frame ? frame.fps + ' FPS · ' + frame.latency + ' ms' : '— FPS · — ms'}
          </span>
          <button
            className="icon"
            aria-pressed={prefs.audio}
            aria-label="Audio warnings"
            onClick={() => {
              if (!prefs.audio) prepareSound()
              update({ audio: !prefs.audio })
            }}
          >
            {prefs.audio ? <Volume2 /> : <VolumeX />}
          </button>
          {document.fullscreenEnabled && (
            <button
              className="icon"
              aria-label="Toggle fullscreen"
              onClick={() =>
                void (
                  document.fullscreenElement
                    ? document.exitFullscreen()
                    : stage.current!.requestFullscreen()
                ).catch(() => fail('Fullscreen unavailable.'))
              }
            >
              <Maximize />
            </button>
          )}
        </div>
        {error && (
          <p className="banner" role="alert">
            {error}
          </p>
        )}
      </div>
      {!prefs.visual && <p>Visual warnings are disabled in Settings.</p>}
      {history.length > 0 && (
        <Panel title="Session hazards">
          {history.map((e) => (
            <EventRow key={e.id} event={e} />
          ))}
        </Panel>
      )}
    </div>
  )
}
