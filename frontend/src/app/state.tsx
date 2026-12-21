import { createContext, useContext, useState, useEffect, useMemo, type ReactNode } from 'react'
import { useQuery, QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MotionConfig } from 'motion/react'
import { rest, isFresh, expiresMs, ServiceError, type Gateway } from '../api/client'
import type { Overview, Health } from '../domain/contracts'

import { hosted } from '../api/session'
const initial = {
  dark: false,
  reduced: false,
  large: false,
  visual: true,
  confidence: 0,
  origin: hosted ? location.origin : '',
}
type Preferences = typeof initial
const labels = {
  unconfigured: 'Backend not configured',
  loading: 'Loading…',
  unavailable: 'Service unavailable',
  failed: 'Unable to retrieve valid data',
  stale: 'Data out of date',
  ready: 'Connected',
}
type Resource<T> = {
  state: keyof typeof labels
  label: string
  data: T | undefined
  refresh: () => void
}
type State = {
  prefs: Preferences
  update: (p: Partial<Preferences>) => void
  api: Gateway
  health: Resource<Health>
  overview: Resource<Overview>
  refresh: () => void
}
const Context = createContext<State | null>(null)
export function useApp() {
  const ctx = useContext(Context)
  if (!ctx) throw Error('Missing application state')
  return ctx
}
export function useResource<T extends { asOf: string }>(
  origin: string,
  name: string,
  read: (s: AbortSignal) => Promise<T>,
  enabled = true,
): Resource<T> {
  const query = useQuery({
    queryKey: [name, origin],
    enabled: !!origin && enabled,
    queryFn: ({ signal }) => read(signal),
    refetchInterval: 20000,
    retry: false,
    networkMode: 'always',
  })
  const [, render] = useState(0)
  const stamp = query.data?.asOf
  useEffect(() => {
    if (!stamp || !isFresh(stamp)) return
    const timer = setTimeout(
      () => render((v) => v + 1),
      Math.max(1, Date.parse(stamp) + expiresMs - Date.now() + 1),
    )
    return () => clearTimeout(timer)
  }, [stamp])
  const state = !origin
    ? 'unconfigured'
    : !enabled
      ? 'unavailable'
      : query.isError
        ? query.error instanceof ServiceError
          ? query.error.kind
          : 'failed'
        : !query.data
          ? 'loading'
          : isFresh(query.data.asOf)
            ? 'ready'
            : 'stale'
  return {
    state,
    label: labels[state],
    data: state === 'ready' ? query.data : undefined,
    refresh: () => {
      if (origin && enabled) void query.refetch()
    },
  }
}
function Connected({ children }: { children: ReactNode }) {
  const [prefs, set] = useState(initial)
  const { origin, dark, reduced, large } = prefs
  const api = useMemo(() => rest(origin), [origin])
  const health = useResource(origin, 'health', api.health)
  const overview = useResource(origin, 'overview', api.overview)
  useEffect(() => {
    const root = document.documentElement
    root.dataset.theme = dark ? 'dark' : 'light'
    root.dataset.reduce = String(reduced)
    root.style.fontSize = large ? '16px' : '14px'
  }, [dark, reduced, large])
  return (
    <MotionConfig reducedMotion={reduced ? 'always' : 'user'}>
      <Context.Provider
        key={origin}
        value={{
          prefs,
          update: (delta) => set((prev) => ({ ...prev, ...delta })),
          api,
          health,
          overview,
          refresh: () => {
            health.refresh()
            overview.refresh()
          },
        }}
      >
        {children}
      </Context.Provider>
    </MotionConfig>
  )
}
export function Provider({ children }: { children: ReactNode }) {
  const [client] = useState(() => new QueryClient({ defaultOptions: { queries: { gcTime: 0 } } }))
  return (
    <QueryClientProvider client={client}>
      <Connected>{children}</Connected>
    </QueryClientProvider>
  )
}
