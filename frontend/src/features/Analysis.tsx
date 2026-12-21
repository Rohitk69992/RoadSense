import { useEffect, useState, useRef, useCallback, useMemo } from 'react'
import { UploadCloud, ScanLine, X } from 'lucide-react'
import { useApp } from '../app/state'
import { Overlay } from '../shared/Overlay'
import { Panel, Export, clock, Risk } from '../shared/ui'
import { validateFile, waitForPoll } from '../services/video'
import type { Job } from '../domain/contracts'

function timestamp(seconds: number) {
  return clock(seconds) + '.' + String(Math.floor((seconds % 1) * 1000)).padStart(3, '0')
}
export default function Analysis() {
  const { prefs, api, data } = useApp()
  const [file, choose] = useState<File>()
  const [error, fail] = useState('')
  const [job, set] = useState<Job>()
  const [url, src] = useState('')
  const [time, tick] = useState(0)
  const [duration, length] = useState(0)
  const [drag, hover] = useState(false)
  const [busy, working] = useState(false)
  const video = useRef<HTMLVideoElement>(null)
  const input = useRef<HTMLInputElement>(null)
  const current = useRef<{ controller: AbortController; id?: string } | null>(null)
  const cancel = useCallback(() => {
    const task = current.current
    current.current = null
    task?.controller.abort()
    if (task?.id)
      void api
        .cancel(task.id)
        .catch(() => fail('Local analysis stopped. Remote cancellation unconfirmed.'))
  }, [api])
  useEffect(() => {
    if (!file) return
    const url = URL.createObjectURL(file)
    src(url)
    return () => {
      cancel()
      URL.revokeObjectURL(url)
    }
  }, [file, cancel])
  function load(next?: File) {
    if (file === next && next) return
    const message = next ? validateFile(next) : ''
    cancel()
    working(false)
    fail(message)
    set(undefined)
    choose(message ? undefined : next)
    length(0)
    tick(0)
    src('')
  }
  async function analyze() {
    if (!file || !duration) return
    const task: { controller: AbortController; id?: string } = { controller: new AbortController() }
    current.current = task
    const signal = task.controller.signal
    working(true)
    fail('')
    set(undefined)
    try {
      let result = await api.analyze(file, duration, signal)
      while (!signal.aborted) {
        task.id = result.id
        set(result)
        if (result.status === 'complete' || result.status === 'cancelled') break
        if (result.status === 'failed') throw Error('Analysis failed')
        await waitForPoll(signal)
        result = await api.poll(result.id, signal)
      }
    } catch {
      if (!signal.aborted) fail('Analysis failed. Check the connection and retry.')
    } finally {
      if (!signal.aborted) {
        current.current = null
        working(false)
      }
    }
  }
  function seek(offset: number) {
    const player = video.current
    if (!player) return
    player.pause()
    player.currentTime = offset
    tick(offset)
  }
  const complete = job?.status === 'complete'
  const events = useMemo(
    () =>
      job?.status === 'complete'
        ? job.events
            .filter((e) => e.offset <= duration && e.confidence * 100 >= prefs.confidence)
            .sort((a, b) => a.offset - b.offset)
        : [],
    [job, duration, prefs.confidence],
  )
  return (
    <div className="stack">
      {!file ? (
        <div
          className={'drop panel ' + (drag ? 'dragging' : '')}
          onDragOver={(e) => {
            e.preventDefault()
            hover(true)
          }}
          onDragLeave={() => hover(false)}
          onDrop={(e) => {
            e.preventDefault()
            hover(false)
            load(e.dataTransfer.files[0])
          }}
        >
          <UploadCloud />
          <h2>Drop a road video here</h2>
          <p>MP4 or WebM · Up to 500 MB</p>
          <button className="btn primary" onClick={() => input.current?.click()}>
            Choose video
          </button>
          <input
            ref={input}
            hidden
            type="file"
            accept="video/mp4,video/webm"
            onChange={(e) => {
              load(e.target.files?.[0])
              e.target.value = ''
            }}
          />
        </div>
      ) : (
        <div className="columns">
          <div className="stack">
            <div className="between">
              <b>{file.name}</b>
              <button className="btn" onClick={() => load()}>
                <X />
                Remove
              </button>
            </div>
            <div className="player">
              <video
                ref={video}
                controls
                playsInline
                src={url || undefined}
                onLoadedMetadata={(e) => {
                  const d = e.currentTarget.duration
                  if (Number.isFinite(d) && d > 0) length(d)
                  else fail('Video duration unavailable. Try another clip.')
                }}
                onSeeked={(e) => tick(e.currentTarget.currentTime)}
                onTimeUpdate={(e) => tick(e.currentTarget.currentTime)}
                onError={() => {
                  if (url) {
                    cancel()
                    working(false)
                    length(0)
                    fail('This video could not be decoded. Choose a different file.')
                  }
                }}
              />
              <Overlay
                events={events.filter(
                  (e) =>
                    time + Math.min(0.035, duration / 25) >= e.offset &&
                    time < e.offset + Math.min(1, duration / 5),
                )}
                w={video.current?.videoWidth ?? 0}
                h={video.current?.videoHeight ?? 0}
              />
              {prefs.sim && <b className="simulation-label">SIMULATION · No inference</b>}
            </div>
            <div className="timeline">
              {events.map((e) => (
                <button
                  key={e.id}
                  title={timestamp(e.offset)}
                  aria-label={'Seek to ' + timestamp(e.offset)}
                  className={e.risk.level}
                  style={{ left: (100 * e.offset) / duration + '%' }}
                  onClick={() => seek(e.offset)}
                />
              ))}
            </div>
          </div>
          <Panel title="Analysis summary">
            <div className="pad stack">
              <p>
                {clock(duration)} ·{' '}
                {prefs.sim ? 'Simulated events only' : 'Upload to configured API'}
              </p>
              {busy ? (
                <>
                  <progress aria-label="Analysis progress" max="1" value={job?.progress} />
                  <span role="status">
                    {job ? Math.round(job.progress * 100) + '%' : 'Preparing video…'}
                  </span>
                  <button
                    className="btn"
                    onClick={() => {
                      cancel()
                      working(false)
                      set(undefined)
                      fail('Analysis cancelled.')
                    }}
                  >
                    Cancel
                  </button>
                </>
              ) : (
                <button className="btn primary" disabled={!duration || !data} onClick={analyze}>
                  <ScanLine />
                  {prefs.sim ? 'Simulate analysis' : 'Upload and analyze'}
                </button>
              )}
              {job?.status === 'cancelled' && <p>Analysis cancelled.</p>}
              {complete && (
                <>
                  <b>{events.length} events above threshold</b>
                  <Export name="analysis" data={{ duration, events }} />
                </>
              )}
            </div>
            {events.map((e) => (
              <button className="between line" key={e.id} onClick={() => seek(e.offset)}>
                {timestamp(e.offset)} · Pothole
                <Risk level={e.risk.level} />
              </button>
            ))}
          </Panel>
        </div>
      )}
      {error && (
        <p role="alert" className="banner">
          {error}
        </p>
      )}
      <p className="muted">
        {prefs.sim
          ? 'Simulation stays in this tab. Timeline events and boxes are synthetic.'
          : 'Playback is local. Analysis sends the selected video to ' + prefs.origin + '.'}
      </p>
    </div>
  )
}
