import { useEffect, useRef } from 'react'
import { land } from './land'
const rad = Math.PI / 180
export default function Globe({ still }: { still: boolean }) {
  const ref = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const node = ref.current!,
      context2d = node.getContext('2d')
    if (!context2d) return
    const ctx = context2d
    const ink = getComputedStyle(node).color
    let frame = 0,
      active = false
    function draw() {
      frame = 0
      if (!active || document.hidden) return
      const r = node.width / 2
      const progress = still
        ? 0.5
        : (innerHeight - node.getBoundingClientRect().top) / (innerHeight + node.clientHeight)
      const angle = (progress - 0.5) * 2.6 - 0.45
      ctx.clearRect(0, 0, 2 * r, 2 * r)
      ctx.fillStyle = ink
      for (let y = 0; y < land.length; y += 2) {
        const lat = (y - 89) * rad,
          c = Math.cos(lat),
          s = Math.sin(lat)
        for (let x = 0; x < land[y].length; x += 2) {
          for (let lon = land[y][x]; lon < land[y][x + 1]; lon += 1.65 / c) {
            const a = lon * rad + angle,
              z = c * Math.cos(a)
            if (z < 0) continue
            const size = r * 0.009 * (0.6 + z * 0.6)
            ctx.fillRect(r * (1 + c * Math.sin(a)), r * (1 - s), size, size)
          }
        }
      }
      node.dataset.ready = 'true'
    }
    function schedule() {
      if (active && !document.hidden && !frame) frame = requestAnimationFrame(draw)
    }
    const io = new IntersectionObserver(([e]) => {
      active = e.isIntersecting
      schedule()
    })
    io.observe(node)
    if (!still) window.addEventListener('scroll', schedule, { passive: true })
    document.addEventListener('visibilitychange', schedule)
    node.addEventListener('contextrestored', schedule)
    return () => {
      io.disconnect()
      cancelAnimationFrame(frame)
      window.removeEventListener('scroll', schedule)
      document.removeEventListener('visibilitychange', schedule)
      node.removeEventListener('contextrestored', schedule)
    }
  }, [still])
  return <canvas ref={ref} width={800} height={800} aria-hidden="true" />
}
