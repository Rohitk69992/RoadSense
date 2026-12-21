import { useRef, useState, useLayoutEffect } from 'react'
import { confidence } from './format'
import type { EventData } from '../domain/contracts'
// Use CSS pixels throughout. The browser rasterizes vector borders at screen density.
export function transform(
  b: NonNullable<EventData['box']>,
  width: number,
  height: number,
  sourceW: number,
  sourceH: number,
) {
  const scale = Math.min(width / sourceW, height / sourceH)
  const w = sourceW * scale,
    h = sourceH * scale
  return {
    left: (width - w) / 2 + b.x * w,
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
                {e.risk?.level ?? 'Unknown'} · {e.tracking ? '#' + e.tracking.id + ' · ' : ''}
                {confidence(e.confidence)}
                {e.depth?.calibration === 'validated' && ' · ' + e.depth.meters + ' m'}
              </span>
            </div>
          )
        })}
    </div>
  )
}
