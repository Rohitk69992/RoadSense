import { lazy, Suspense, useEffect, useRef, Component, type ReactNode } from 'react'
import { Routes, Route, NavLink, Link, useLocation, Navigate } from 'react-router-dom'
import { Bell, Moon, Sun, X, Menu, ArrowUpRight } from 'lucide-react'
import { useApp } from './state'
import { motion } from 'motion/react'
import { Brand } from '../shared/Brand'
import { reveal, useQuality } from './motion'

import { hosted } from '../api/session'
const Landing = lazy(() => import('../story/Landing'))
const pages = [
  ['/workspace', 'Command Center', lazy(() => import('../features/Home'))],
  ['/video', 'Video Analysis', lazy(() => import('../features/Analysis'))],
  ['/map', 'Hazard Map', lazy(() => import('../features/MapPage'))],
  ['/trips', 'Trip History', lazy(() => import('../features/Trips'))],
  ['/alerts', 'Alert Center', lazy(() => import('../features/Alerts'))],
  ['/settings', 'Settings', lazy(() => import('../features/Settings'))],
  ...(hosted ? [['/live', 'Live camera', lazy(() => import('../features/Live'))] as const] : []),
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
  const mobile = useRef<HTMLDialogElement>(null)
  const current = pages.findIndex((p) => p[0] === pathname.replace(/\/$/, '').toLowerCase())
  const title = pages[current]?.[1] ?? 'RoadSense'
  const landing = pathname === '/'
  const unread = prefs.visual && overview.data?.alerts?.some((a) => a.acknowledged === false)
  const main = useRef<HTMLElement>(null)
  const quality = useQuality(prefs.reduced)
  useEffect(() => {
    document.title = landing ? 'RoadSense · Road surface intelligence' : title + ' · RoadSense'
    mobile.current?.close()
    main.current?.focus({ preventScroll: true })
    window.scrollTo(0, 0)
  }, [title, landing])
  const nav = (
    <nav aria-label="Main navigation">
      {pages.map(([url, label], i) => (
        <NavLink key={url} to={url} onClick={() => mobile.current?.close()}>
          <span className="route-number" aria-hidden="true" data-index={'0' + (i + 1)} />
          {label}
        </NavLink>
      ))}
    </nav>
  )
  return (
    <div className={landing ? 'site' : 'workspace'} data-quality={quality}>
      <a className="skip" href="#content">
        Skip to content
      </a>
      {!landing && (
        <>
          <header className="bar">
            <Brand />
            {nav}
            <div className="tools">
              <button
                className="icon theme"
                aria-label="Toggle dark mode"
                aria-pressed={prefs.dark}
                onClick={() => update({ dark: !prefs.dark })}
              >
                {prefs.dark ? <Sun /> : <Moon />}
              </button>
              <Link
                aria-label={unread ? 'View alerts, unread notifications' : 'View alerts'}
                className="icon bell"
                to="/alerts"
              >
                <Bell />
                {unread && <i className="notice" />}
              </Link>
              <button
                className="icon compact"
                aria-label="Open menu"
                onClick={() => mobile.current?.showModal()}
              >
                <Menu />
              </button>
            </div>
          </header>
          <dialog ref={mobile} className="drawer" aria-label="Navigation">
            <div className="between">
              <Brand />
              <button
                className="icon"
                aria-label="Close menu"
                onClick={() => mobile.current?.close()}
              >
                <X />
              </button>
            </div>
            {nav}
          </dialog>
        </>
      )}
      <main id="content" tabIndex={-1} ref={main}>
        {!landing && (
          <>
            <div className="page-title">
              <div>
                <span className="caption">Workspace &nbsp; / &nbsp; 0{current + 1}</span>
                <h1>{title}</h1>
              </div>
              {current === 0 && (
                <Link className="service" to="/settings">
                  <span>{health.data?.status ?? health.label}</span>
                  <ArrowUpRight />
                </Link>
              )}
            </div>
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
          </>
        )}
        <Boundary key={pathname}>
          <Suspense
            fallback={
              <p className="pad" role="status">
                Loading view…
              </p>
            }
          >
            <Routes>
              <Route path="/" element={<Landing quality={quality} />} />
              {pages.map(([url, , Page]) => (
                <Route
                  key={url}
                  path={url}
                  element={
                    <motion.div {...(quality === 'reduced' ? {} : reveal())}>
                      <Page />
                    </motion.div>
                  }
                />
              ))}
              <Route path="*" element={<Navigate replace to="/workspace" />} />
            </Routes>
          </Suspense>
        </Boundary>
      </main>
    </div>
  )
}
