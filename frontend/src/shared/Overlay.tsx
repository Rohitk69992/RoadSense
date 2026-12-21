import { useRef, useState, useLayoutEffect } from 'react'
import { confidence } from './format'
import type { EventData } from '../domain/contracts'
import type { LiveDetectionItem } from '../domain/liveContracts'

// Use CSS pixels throughout. Handles object-fit: contain letterboxing & optional mirroring.
export function transform(
  b: NonNullable<EventData['box']>,
  width: number,
  height: number,
  sourceW: number,
  sourceH: number,
  mirrored = false,
) {
  const scale = Math.min(width / sourceW, height / sourceH)
  const w = sourceW * scale
  const h = sourceH * scale
  const rawX = mirrored ? 1 - (b.x + b.w) : b.x
  return {
    left: (width - w) / 2 + rawX * w,
    top: (height - h) / 2 + b.y * h,
    width: b.w * w,
    height: b.h * h,
  }
}

export function Overlay({ events, w, h }: { events: EventData[]; w: number; h: number }) {
  const ref = useRef<HTMLDivElement>(null)
  const [size, set] = useState([0, 0])
  useLayoutEffect(() => {
    const observer = new ResizeObserver(([{ contentRect: r }]) => set([r.width, r.height]))
    observer.observe(ref.current!)
    return () => observer.disconnect()
  }, [])
  return (
    <div ref={ref} className="overlay">
      {!!(size[0] && size[1] && w && h) &&
        events.map((e) => {
          if (!e.box) return null
          const rect = transform(e.box, size[0], size[1], w, h)
          return (
            <div key={e.id} className={'box ' + (e.risk?.level ?? 'Unknown')} style={rect}>
              <span
                style={{
                  top: rect.top > 28 ? -26 : 0,
                  left: Math.min(0, Math.max(-rect.left, size[0] - rect.left - 195)),
                }}
              >
                {e.risk?.level ?? 'Unassessed'} · {e.tracking ? '#' + e.tracking.id + ' · ' : ''}
                {confidence(e.confidence)}
                {e.depth?.calibration === 'validated' && ' · ' + e.depth.meters + ' m'}
              </span>
            </div>
          )
        })}
    </div>
  )
}

export function LiveOverlay({
  detections,
  sourceWidth,
  sourceHeight,
  mirrored = false,
  minConfidence = 0,
}: {
  detections: LiveDetectionItem[]
  sourceWidth: number
  sourceHeight: number
  mirrored?: boolean
  minConfidence?: number
}) {
  const ref = useRef<HTMLDivElement>(null)
  const [size, setSize] = useState([0, 0])
  useLayoutEffect(() => {
    const node = ref.current
    if (!node) return
    const observer = new ResizeObserver(([{ contentRect: r }]) => setSize([r.width, r.height]))
    observer.observe(node)
    return () => observer.disconnect()
  }, [])

  const visible = detections.filter((d) => d.confidence * 100 >= minConfidence)
  return (
    <div ref={ref} className="overlay" role="region" aria-live="polite" aria-label="Detection overlay">
      {!!(size[0] && size[1] && sourceWidth && sourceHeight) &&
        visible.map((d, idx) => {
          const rect = transform(d.box, size[0], size[1], sourceWidth, sourceHeight, mirrored)
          const key = d.trackId ? `${d.trackId}-${idx}` : `${d.classId}-${idx}-${Math.round(rect.left)}`
          return (
            <div key={key} className="box live-box" style={rect}>
              <span
                style={{
                  top: rect.top > 28 ? -26 : 0,
                  left: Math.min(0, Math.max(-rect.left, size[0] - rect.left - 220)),
                }}
              >
                {d.className}
                {d.trackId ? ` #${d.trackId.split('-').pop()}` : ''} ·{' '}
                {(d.confidence * 100).toFixed(1)}%
              </span>
            </div>
          )
        })}
    </div>
  )
}
