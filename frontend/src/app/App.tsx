import { lazy, Suspense, useState, useEffect, useRef, Component, type ReactNode } from 'react'
import { Routes, Route, NavLink, Link, useLocation, Navigate } from 'react-router-dom'
import {
  Activity,
  Bell,
  Clapperboard,
  LayoutDashboard,
  Map,
  PanelLeft,
  Route as Road,
  Settings,
  Moon,
  Sun,
  X,
  Menu,
} from 'lucide-react'
import { useApp } from './state'
import { motion } from 'motion/react'
import mark from '../mark.svg'

const pages = [
  ['/', 'Command Center', LayoutDashboard, lazy(() => import('../features/Home'))],
  ['/video', 'Video Analysis', Clapperboard, lazy(() => import('../features/Analysis'))],
  ['/map', 'Hazard Map', Map, lazy(() => import('../features/MapPage'))],
  ['/trips', 'Trip History', Road, lazy(() => import('../features/Trips'))],
  ['/alerts', 'Alert Center', Bell, lazy(() => import('../features/Alerts'))],
  ['/settings', 'Settings', Settings, lazy(() => import('../features/Settings'))],
] as const
class Boundary extends Component<{ children: ReactNode }> {
  state = { error: false }
  static getDerivedStateFromError() {
    return { error: true }
  }
  render() {
    return this.state.error ? (
      <div className="panel pad" role="alert">
        This view couldn’t load.{' '}
        <button onClick={() => location.reload()}>Reload application</button>
      </div>
    ) : (
      this.props.children
    )
  }
}
export default function App() {
  const { prefs, update, health, overview, refresh } = useApp()
  const { pathname } = useLocation()
  const [collapsed, set] = useState(false)
  const mobile = useRef<HTMLDialogElement>(null)
  const title = pages.find((p) => p[0] === pathname)?.[1] ?? 'RoadSense'
  const unread = prefs.visual && overview.data?.alerts?.some((a) => a.acknowledged === false)
  const main = useRef<HTMLElement>(null)
  useEffect(() => {
    document.title = title + ' · RoadSense'
    main.current?.focus()
    window.scrollTo(0, 0)
    mobile.current?.close()
  }, [title])
  const nav = (
    <>
      <div className="brand">
        <img width="34" height="34" alt="" src={mark} />
        <span>RoadSense</span>
        <button
          className="compact icon"
          aria-label="Close menu"
          onClick={() => mobile.current?.close()}
        >
          <X />
        </button>
      </div>
      <nav aria-label="Main navigation">
        {pages.map(([url, label, Icon]) => (
          <div key={url}>
            {url === '/' && <div className="group">Workspace</div>}
            {url === '/map' && <div className="group">Insights</div>}
            {url === '/alerts' && <div className="group">System</div>}
            <NavLink
              to={url}
              title={label}
              aria-label={label}
              onClick={() => mobile.current?.close()}
            >
              <Icon />
              <span>{label}</span>
              {url === '/alerts' && unread && <i className="notice" />}
            </NavLink>
          </div>
        ))}
      </nav>
      <Link to="/settings" className="connection" title="System diagnostics">
        <Activity />
        <span>
          {health.data?.status ?? health.label}
          <small>Backend status</small>
        </span>
      </Link>
    </>
  )
  return (
    <div className={collapsed ? 'shell collapsed' : 'shell'}>
      <a className="skip" href="#content">
        Skip to content
      </a>
      <aside>{nav}</aside>
      <dialog ref={mobile} className="drawer" aria-label="Navigation">
        {nav}
      </dialog>
      <div className="workspace">
        <header>
          <button className="icon wide" aria-label="Toggle sidebar" onClick={() => set(!collapsed)}>
            <PanelLeft />
          </button>
          <button
            className="icon compact"
            aria-label="Open menu"
            onClick={() => mobile.current?.showModal()}
          >
            <Menu />
          </button>
          <h1>{title}</h1>
          <button
            className="icon theme"
            aria-label="Toggle dark mode"
            onClick={() => update({ dark: !prefs.dark })}
          >
            {prefs.dark ? <Sun /> : <Moon />}
          </button>
          <Link aria-label="View alerts" className="icon bell" to="/alerts">
            <Bell />
            {unread && <i className="notice" />}
          </Link>
        </header>
        <main id="content" ref={main} tabIndex={-1}>
          {['failed', 'stale', 'unavailable'].includes(health.state) && (
            <div role="alert" className="banner">
              {health.label}
              <button onClick={refresh}>Retry</button>
            </div>
          )}
          {health.data?.status === 'degraded' && (
            <div className="banner" role="status">
              Service degraded. Some features may be unavailable.
            </div>
          )}
          <Boundary key={pathname}>
            <Suspense fallback={<p role="status">Loading view…</p>}>
              <motion.div
                initial={
                  prefs.reduced || matchMedia('(prefers-reduced-motion: reduce)').matches
                    ? false
                    : { opacity: 0.75 }
                }
                animate={{ opacity: 1 }}
                transition={{ duration: 0.16 }}
              >
                <Routes>
                  {pages.map(([url, , , Page]) => (
                    <Route key={url} path={url} element={<Page />} />
                  ))}
                  <Route path="*" element={<Navigate replace to="/" />} />
                </Routes>
              </motion.div>
            </Suspense>
          </Boundary>
        </main>
      </div>
    </div>
  )
}
