import { createContext, useContext, useState, useEffect, useMemo, type ReactNode } from 'react'
import { useQuery, QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MotionConfig } from 'motion/react'
import { rest, type Gateway } from '../api/client'
import type { Snapshot } from '../domain/contracts'

const initial = {
  dark: false,
  reduced: false,
  large: false,
  visual: true,
  audio: false,
  buzzer: false,
  confidence: 50,
  device: '',
  origin: location.origin,
  sim: import.meta.env.DEV,
}
type Preferences = typeof initial
type State = {
  prefs: Preferences
  update: (p: Partial<Preferences>) => void
  api: Gateway
  data?: Snapshot
  loading: boolean
  offline: boolean
  refresh: () => void
}
const Context = createContext<State | null>(null)
export function useApp() {
  const ctx = useContext(Context)
  if (!ctx) throw Error('Missing application state')
  return ctx
}
function Connected({
  api,
  prefs,
  update,
  children,
}: {
  api: Gateway
  prefs: Preferences
  update: State['update']
  children: ReactNode
}) {
  const query = useQuery({
    queryKey: ['overview', prefs.sim, prefs.origin],
    queryFn: ({ signal }) => api.read(signal),
    refetchInterval: prefs.sim ? false : 20000,
    retry: false,
    networkMode: 'always',
  })
  return (
    <Context.Provider
      value={{
        prefs,
        update,
        api,
        data: query.isError ? undefined : query.data,
        loading: query.isPending,
        offline: query.isError,
        refresh: () => void query.refetch(),
      }}
    >
      {children}
    </Context.Provider>
  )
}
export function Provider({ children }: { children: ReactNode }) {
  const [prefs, set] = useState(initial)
  const { origin, sim, dark, reduced, large } = prefs
  const [simulation, ready] = useState<Gateway>()
  useEffect(() => {
    if (import.meta.env.DEV)
      void import('../development/fixtures')
        .then((m) => ready(m.createSimulation()))
        .catch(() => set((p) => ({ ...p, sim: false })))
  }, [])
  const api = useMemo(() => (sim ? simulation : rest(origin)), [origin, sim, simulation])
  const [client] = useState(() => new QueryClient({ defaultOptions: { queries: { gcTime: 0 } } }))
  useEffect(() => {
    const root = document.documentElement
    root.dataset.theme = dark ? 'dark' : 'light'
    root.dataset.reduce = String(reduced)
    root.style.fontSize = large ? '16px' : '14px'
  }, [dark, reduced, large])
  if (!api) return <p role="status">Preparing workspace…</p>
  return (
    <MotionConfig reducedMotion={reduced ? 'always' : 'user'}>
      <QueryClientProvider client={client} key={sim ? 'demo' : origin}>
        <Connected
          prefs={prefs}
          update={(delta) => set((prev) => ({ ...prev, ...delta }))}
          api={api}
        >
          {children}
        </Connected>
      </QueryClientProvider>
    </MotionConfig>
  )
}
