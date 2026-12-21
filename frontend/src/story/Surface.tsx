import { useEffect, useRef } from 'react'
import { clamp, quality, tempo, type Quality } from '../app/motion'
const { sin, cos, exp, pow, abs } = Math
const hill = (v: number) => exp(-v * v)
function noise(n: number) {
  const v = sin(n * 131.13) * 14375.56
  return v - Math.floor(v)
}
// Decorative perspective drawing. Coordinates are normalized to the print area.
function landscape(cols: number, rows: number) {
  const points = []
  for (let j = 0; j <= rows; j++) {
    const t = pow(j / rows, 1.4),
      y = 0.415 + t * 0.68
    const bend =
      0.709 +
      0.027 * sin(t * 24 - 1) * exp(-8 * t) -
      0.092 * hill((t - 0.14) / 0.078) +
      0.109 * hill((t - 0.377) / 0.152) -
      0.395 * pow(t, 2.06)
    const width = 0.003 + 0.135 * pow(t, 1.36)
    for (const side of [-1, 1]) {
      for (let i = 0; i < cols; i++) {
        const f = i / (cols - 1),
          dx = f * (side === 1 ? 1.035 - bend : bend + 0.03)
        const x = bend + side * (width + dx)
        const ridge =
          hill((t - 0.045) / 0.22) *
            (0.235 * hill((x - 0.91) / 0.13) + 0.15 * hill((x - 0.52) / 0.105) + 0.031) +
          0.145 * hill((t - 0.38) / 0.21) * hill((x - 0.48) / 0.16) +
          0.2 * hill((t - 0.71) / 0.25) * hill((x - 0.98) / 0.16)
        const h =
          ridge *
          (0.83 +
            0.16 * sin(x * 32 + t * 11) +
            0.09 * sin(x * 63 - t * 18) +
            0.055 * cos(132 * x + t * 29) +
            0.025 * sin(310 * x - 30 * t))
        const detail =
          0.018 * sin(dx * 57 + sin(31 * t) * 1.4 + t * 18) +
          0.014 * sin(65 * t + dx * 40) +
          0.004 * sin(x * 130 + 54 * t)
        const level = clamp(dx * 23) * (h + detail)
        const seed: number = points.length
        points.push({
          x,
          y,
          level,
          dx,
          side,
          t,
          rand: noise(seed),
          scatter: noise(seed + 6.7) - 0.5,
        })
      }
    }
  }
  return points
}
type Props = { mode: number; quality: Quality }
export default function Surface({ mode, quality: level }: Props) {
  const ref = useRef<HTMLCanvasElement>(null)
  const choice = useRef(mode)
  useEffect(() => {
    choice.current = mode
    ref.current?.dispatchEvent(new Event('study'))
  }, [mode])
  useEffect(() => {
    const canvas = ref.current!
    const context2d = canvas.getContext('2d', { alpha: false })
    if (!context2d) return
    const ctx = context2d
    const settings = quality[level],
      reduced = level === 'reduced'
    const cols = settings.columns,
      rows = settings.rows
    const points = landscape(cols, rows)
    const style = getComputedStyle(canvas)
    const ink = style.getPropertyValue('--black').trim(),
      paper = style.getPropertyValue('--white').trim()
    let frame = 0,
      visible = false,
      start = 0,
      last = 0,
      mode = choice.current,
      scroll = 0,
      px = 0,
      py = 0,
      targetX = 0,
      targetY = 0
    const xy = new Float32Array(points.length * 2)
    function draw(now: number) {
      frame = 0
      if (!visible || document.hidden) return
      if (!reduced && now - last < 1000 / settings.fps - 1) {
        schedule()
        return
      }
      last = now
      if (!start) start = now
      const w = canvas.width,
        h = canvas.height
      const intro = reduced ? 1 : 1 - pow(1 - clamp((now - start) / tempo.assembly), 4)
      const k = reduced ? 1 : 0.18
      mode += (choice.current - mode) * k
      px += (targetX - px) * k
      py += (targetY - py) * k
      const flatten = clamp(mode - 1) * 0.79 + scroll * 0.22
      const mesh = clamp(mode)
      ctx.globalAlpha = 1
      ctx.fillStyle = ink
      ctx.fillRect(0, 0, w, h)
      ctx.strokeStyle = paper
      ctx.fillStyle = paper
      const unit = Math.max(1, w / 1450)
      for (let n = 0; n < points.length; n++) {
        const p = points[n],
          fade = (1 - intro) * (0.25 + p.rand)
        const wobble = sin(p.dx * 28 + p.t * 13) * clamp(p.dx * 18)
        xy[n * 2] =
          w *
          (p.x +
            fade * p.scatter * 0.6 +
            px * (p.t - 0.36) * tempo.intensity +
            scroll * wobble * 0.012)
        xy[n * 2 + 1] =
          h *
          (p.y -
            p.level * (1 - flatten) +
            (p.rand - 0.5) * fade * 0.68 +
            py * wobble * 0.019 +
            scroll * (p.t - 0.63) * 0.12)
      }
      ctx.lineWidth = unit * 0.66
      for (let j = 0; j <= rows; j++) {
        const left = j * cols * 4,
          right = left + cols * 2,
          t = points[left / 2].t
        const gap = right - left
        if (j) {
          ctx.fillStyle = ink
          ctx.globalAlpha = intro
          ctx.beginPath()
          for (const i of [left - gap * 2, right - gap * 2, right, left])
            ctx.lineTo(xy[i], xy[i + 1])
          ctx.fill()
        }
        ctx.fillStyle = paper
        for (const base of [left, right]) {
          ctx.beginPath()
          for (let i = base; i < base + gap; i += 2) ctx.lineTo(xy[i], xy[i + 1])
          ctx.globalAlpha = intro * intro * (0.11 + 0.28 * mesh + 0.07 * sin(j * 0.52))
          ctx.stroke()
          for (let i = base; i < base + gap; i += 2) {
            const p = points[i / 2]
            const r = unit * (0.48 + p.rand * 1.23 + t * 0.64)
            const near = exp(-p.dx * 58)
            ctx.globalAlpha = clamp(
              (0.17 + p.rand * 0.57 + near * 0.45 + p.level * 1.5) * (1 - 0.38 * mesh),
            )
            ctx.fillRect(xy[i], xy[i + 1], r, r)
            if (p.rand > 0.75) {
              ctx.globalAlpha *= 0.54
              ctx.fillRect(
                xy[i] + p.scatter * 11 * unit,
                xy[i + 1] - (p.rand - 0.75) * unit * 56,
                r * 0.78,
                r * 0.78,
              )
            }
          }
        }
      }
      // Painted edge lines, broken centre stripe and grazing light on the two shoulders.
      ctx.globalAlpha = intro
      for (const fraction of [
        -1.09, -1, -0.94, -0.72, -0.57, -0.4, 0, 0.4, 0.57, 0.72, 0.94, 1, 1.09,
      ]) {
        const edge = abs(fraction)
        ctx.globalAlpha =
          intro * intro * (edge === 1 ? 0.97 : edge === 0 ? 0.94 : edge > 0.9 ? 0.54 : 0.13)
        ctx.beginPath()
        for (let j = 0; j <= rows; j++) {
          const i = j * cols * 4
          const x = xy[i] + (xy[i + cols * 2] - xy[i]) * (fraction + 1) * 0.5
          if (edge === 0 && (Math.log(1 + points[i / 2].t * 12) * 9) % 1 < 0.42)
            ctx.moveTo(x, xy[i + 1])
          else ctx.lineTo(x, xy[i + 1])
        }
        ctx.lineWidth = unit * (edge === 1 ? 2 : edge === 0 ? 2.6 : 0.8)
        ctx.stroke()
      }
      if (mesh > 0.02) {
        ctx.lineWidth = 0.55 * unit
        ctx.globalAlpha = 0.33 * mesh
        ctx.beginPath()
        for (let i = 0; i < cols * 2; i += 5)
          for (let j = 0; j <= rows; j++) {
            const ix = (j * cols * 2 + i) * 2
            if (j) ctx.lineTo(xy[ix], xy[ix + 1])
            else ctx.moveTo(xy[ix], xy[ix + 1])
          }
        ctx.stroke()
      }
      canvas.dataset.ready = 'true'
      if (
        !reduced &&
        (intro < 1 || abs(mode - choice.current) + abs(targetX - px) + abs(targetY - py) > 0.004)
      )
        schedule()
    }
    function schedule() {
      if (visible && !frame && !document.hidden) frame = requestAnimationFrame(draw)
    }
    function size() {
      const ratio = Math.min(
        devicePixelRatio,
        settings.dpr,
        2600 / Math.max(1, canvas.clientWidth, canvas.clientHeight),
      )
      canvas.width = Math.round(canvas.clientWidth * ratio)
      canvas.height = Math.round(canvas.clientHeight * ratio)
      schedule()
    }
    function pan(e: PointerEvent) {
      if (reduced || !visible || e.pointerType !== 'mouse') return
      targetX = e.clientX / innerWidth - 0.5
      targetY = e.clientY / innerHeight - 0.5
      schedule()
    }
    function shift() {
      if (!reduced && visible) {
        scroll = clamp(scrollY / innerHeight)
        schedule()
      }
    }
    function visibility() {
      if (document.hidden || !visible) {
        cancelAnimationFrame(frame)
        frame = 0
      } else {
        shift()
        schedule()
      }
    }
    const io = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting
      visibility()
    })
    const ro = new ResizeObserver(size)
    io.observe(canvas)
    ro.observe(canvas)
    document.addEventListener('visibilitychange', visibility)
    window.addEventListener('pointermove', pan)
    window.addEventListener('scroll', shift, { passive: true })
    canvas.addEventListener('study', schedule)
    const lost = () => {
      delete canvas.dataset.ready
    }
    canvas.addEventListener('contextlost', lost)
    canvas.addEventListener('contextrestored', size)
    return () => {
      cancelAnimationFrame(frame)
      io.disconnect()
      ro.disconnect()
      document.removeEventListener('visibilitychange', visibility)
      window.removeEventListener('pointermove', pan)
      window.removeEventListener('scroll', shift)
      canvas.removeEventListener('study', schedule)
      canvas.removeEventListener('contextlost', lost)
      canvas.removeEventListener('contextrestored', size)
    }
  }, [level])
  return <canvas ref={ref} aria-hidden="true" className="surface" />
}
