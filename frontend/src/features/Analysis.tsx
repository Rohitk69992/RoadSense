import { useEffect, useState, useRef, useCallback, useMemo } from 'react'
import { FileVideo, ScanLine, X } from 'lucide-react'
import { useApp } from '../app/state'
import { Overlay } from '../shared/Overlay'
import { clock } from '../shared/format'
import { Panel, Export, Risk } from '../shared/ui'
import { validateFile, waitForPoll } from '../services/video'
import { canAnalyze, type Job } from '../domain/contracts'

function timestamp(seconds: number) {
  return clock(seconds) + '.' + String(Math.floor((seconds % 1) * 1000)).padStart(3, '0')
}
import { hosted } from '../api/session'
export default function Analysis() {
  const { prefs, api, health } = useApp()
  const ready = canAnalyze(health.data)
  const [file, choose] = useState<File>()
  const [error, fail] = useState('')
  const [job, set] = useState<Job>()
  const [url, src] = useState('')
  const [time, tick] = useState(0)
  const [duration, length] = useState<number>()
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
    length(undefined)
    tick(0)
    src('')
  }
  async function analyze() {
    if (!file || !duration || !ready) return
    const task: { controller: AbortController; id?: string } = { controller: new AbortController() }
    current.current = task
    const signal = task.controller.signal
    working(true)
    fail('')
    set(undefined)
    try {
      let result = await api.analyze(file, signal)
      while (!signal.aborted) {
        if (result.status === 'complete' && result.processingRef !== health.data?.processingRef)
          throw Error('Unexpected processing reference')
        if (
          result.status === 'complete' &&
          result.events?.some(
            (e) => e.offset > duration || (e.endOffset != null && e.endOffset > duration),
          )
        )
          throw Error('Events outside recording')
        task.id = result.id
        set(result)
        if (result.status === 'complete' || result.status === 'cancelled') break
        if (result.status === 'failed') throw Error('Analysis failed')
        await waitForPoll(signal)
        result = await api.poll(result.id, signal)
      }
    } catch {
      if (!signal.aborted) {
        set(undefined)
        fail('Analysis failed or results were invalid. Check the service and retry.')
      }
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
  const complete = !!duration && job?.status === 'complete'
  const events = useMemo(
    () =>
      job?.status === 'complete' && job.events && duration
        ? job.events
            .filter(
              (e) =>
                e.offset <= duration &&
                (e.confidence == null
                  ? prefs.confidence === 0
                  : e.confidence * 100 >= prefs.confidence),
            )
            .sort((a, b) => a.offset - b.offset)
        : [],
    [job, duration, prefs.confidence],
  )
  return (
    <div className="analysis stack">
      <p role="status" className="muted">
        {ready
          ? 'Playback is local. Upload and analyze sends the selected video to ' +
            prefs.origin +
            '.'
          : 'Local preview only. ' + (health.data ? 'Inference unavailable.' : health.label + '.')}
      </p>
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
          <div className="film-mark">
            <FileVideo />
          </div>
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
                    set(undefined)
                    length(undefined)
                    fail('This video could not be decoded. Choose a different file.')
                  }
                }}
              />
              <Overlay
                events={events.filter(
                  (e) => time + 0.035 >= e.offset && time < (e.endOffset ?? e.offset + 0.035),
                )}
                w={video.current?.videoWidth ?? 0}
                h={video.current?.videoHeight ?? 0}
              />
            </div>
            <div className="between playtime">
              <span>{timestamp(time)}</span>
              <span>{clock(duration)}</span>
            </div>
            <div className="timeline">
              {events.map((e) => (
                <button
                  key={e.id}
                  title={timestamp(e.offset)}
                  aria-label={'Seek to ' + timestamp(e.offset)}
                  className={e.risk?.level ?? 'Unknown'}
                  style={{ left: (100 * e.offset) / duration! + '%' }}
                  onClick={() => seek(e.offset)}
                />
              ))}
            </div>
          </div>
          <Panel title="Analysis summary">
            <div className="pad stack">
              <p>
                {clock(duration)} · {complete ? 'Analysis complete' : 'Local recording'}
              </p>
              {busy ? (
                <>
                  <progress
                    aria-label="Analysis progress"
                    max="1"
                    value={job?.progress ?? undefined}
                  />
                  <span role="status">
                    {job?.progress != null
                      ? Math.round(job.progress * 100) + '%'
                      : (job?.status ?? 'Submitting…')}
                  </span>
                  <button
                    className="btn"
                    onClick={() => {
                      cancel()
                      working(false)
                      set(undefined)
                      fail('Local analysis stopped.')
                    }}
                  >
                    Cancel
                  </button>
                </>
              ) : (
                <button className="btn primary" disabled={!duration || !ready} onClick={analyze}>
                  <ScanLine />
                  Upload and analyze
                </button>
              )}
              {job?.status === 'cancelled' && <p>Analysis cancelled.</p>}
              {complete && (
                <>
                  <b>{events.length} matching events</b>
                  {hosted && job && (
                    <a className="btn" href={'/api/v1/jobs/' + job.id + '/download'}>
                      Download annotated video
                    </a>
                  )}
                  <Export
                    name="analysis"
                    data={{ ...job, duration, events, displayThreshold: prefs.confidence }}
                  />
                </>
              )}
            </div>
            {events.map((e) => (
              <button className="between line" key={e.id} onClick={() => seek(e.offset)}>
                {timestamp(e.offset)} · Pothole
                <Risk level={e.risk?.level} />
              </button>
            ))}
          </Panel>
        </div>
      )}
      {!file && (
        <div className="video-guide">
          <div>
            <h3>Local playback</h3>
            <p>
              Choose a recording to inspect it on this device. Selecting a file keeps it in your
              browser.
            </p>
          </div>
          <div>
            <h3>Service analysis</h3>
            <p>
              When video processing is available, use Upload and analyze to send the clip. Review
              returned events on the timeline.
            </p>
          </div>
        </div>
      )}
      {error && (
        <p role="alert" className="banner">
          {error}
        </p>
      )}
    </div>
  )
}
