import { useEffect, type RefObject } from 'react'
import { clamp } from '../app/motion'

// Update local CSS variables, never React state, as the reader moves between plates.
export function useStory(ref: RefObject<HTMLDivElement | null>, still: boolean) {
  useEffect(() => {
    const nodes = Array.from(ref.current!.querySelectorAll<HTMLElement>('[data-scroll]'))
    let frame = 0
    const active = new Set<HTMLElement>()
    const draw = () => {
      frame = 0
      for (const node of active) {
        const { top, height, left } = node.getBoundingClientRect()
        const flow = clamp((innerHeight - top) / (innerHeight + height))
        const enter =
          clamp((innerHeight * 0.93 - top) / (innerHeight * 0.62)) *
          clamp(1 - Math.max(0, left) / innerWidth)
        const progress = clamp(-top / Math.max(1, height - innerHeight))
        node.style.setProperty('--enter', String(still ? 1 : enter))
        node.style.setProperty('--flow', String(still ? 0.5 : flow))
        node.style.setProperty('--progress', String(still ? 0 : progress))
      }
    }
    function schedule() {
      if (!frame && !document.hidden) frame = requestAnimationFrame(draw)
    }
    const io = new IntersectionObserver(
      (entries) => {
        for (const e of entries) {
          const el = e.target as HTMLElement
          if (e.isIntersecting) active.add(el)
          else active.delete(el)
        }
        schedule()
      },
      { rootMargin: '100px' },
    )
    for (const el of nodes) io.observe(el)
    window.addEventListener('resize', schedule)
    if (!still) window.addEventListener('scroll', schedule, { passive: true })
    document.addEventListener('visibilitychange', schedule)
    return () => {
      io.disconnect()
      cancelAnimationFrame(frame)
      window.removeEventListener('resize', schedule)
      window.removeEventListener('scroll', schedule)
      document.removeEventListener('visibilitychange', schedule)
    }
  }, [ref, still])
}
