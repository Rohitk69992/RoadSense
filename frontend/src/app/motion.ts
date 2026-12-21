import { useCallback, useEffect, useState } from 'react'

export const tempo = {
  enter: 0.56,
  exit: 0.24,
  stagger: 0.07,
  chart: 680,
  assembly: 1050,
  intensity: 0.075,
  ease: [0.22, 1, 0.36, 1] as [number, number, number, number],
}
export const quality = {
  high: { columns: 260, rows: 158, dpr: 1.65, fps: 40 },
  balanced: { columns: 176, rows: 115, dpr: 1.25, fps: 30 },
  reduced: { columns: 128, rows: 90, dpr: 1, fps: 0 },
}
export type Quality = keyof typeof quality
export function useQuality(reduce = false): Quality {
  const media = '(prefers-reduced-motion: reduce)'
  const level = useCallback((): Quality => {
    if (reduce || typeof window.matchMedia !== 'function' || matchMedia(media).matches)
      return 'reduced'
    return innerWidth < 900 ||
      navigator.hardwareConcurrency < 6 ||
      ((navigator as Navigator & { deviceMemory?: number }).deviceMemory ?? 4) < 4
      ? 'balanced'
      : 'high'
  }, [reduce])
  const [value, set] = useState(level)
  useEffect(() => {
    if (typeof window.matchMedia !== 'function') return
    const pref = matchMedia(media)
    const sync = () => set(level())
    sync()
    pref.addEventListener('change', sync)
    window.addEventListener('resize', sync)
    return () => {
      pref.removeEventListener('change', sync)
      window.removeEventListener('resize', sync)
    }
  }, [level])
  return reduce ? 'reduced' : value
}
export const clamp = (n: number) => Math.max(0, Math.min(1, n))
export function reveal(index = 0, distance = 18) {
  return {
    initial: { opacity: 0, y: distance },
    animate: { opacity: 1, y: 0 },
    exit: { opacity: 0, y: -distance / 2, transition: { duration: tempo.exit } },
    transition: { duration: tempo.enter, delay: tempo.stagger * index, ease: tempo.ease },
  }
}
