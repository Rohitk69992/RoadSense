import { useState, useRef, type ReactNode } from 'react'
import { ArrowUpRight, ChevronRight, Download, TriangleAlert, X } from 'lucide-react'
import { Link } from 'react-router-dom'
import { severity, type Filter, type EventData, type Level } from '../domain/contracts'
import { useApp } from '../app/state'
export function Panel({
  title,
  link,
  action,
  children,
}: {
  title: string
  link?: [string, string]
  action?: ReactNode
  children: ReactNode
}) {
  return (
    <section className="panel">
      <div className="panel-head">
        <h2>{title}</h2>
        {link && (
          <Link className="text-link" to={link[0]}>
            {link[1]} <ArrowUpRight />
          </Link>
        )}
        {action}
      </div>
      {children}
    </section>
  )
}
export function Empty({ children }: { children?: ReactNode }) {
  const { loading, offline } = useApp()
  return (
    <p className="empty" role="status">
      {loading
        ? 'Loading data…'
        : offline
          ? 'Unavailable while disconnected.'
          : (children ?? 'No records available.')}
    </p>
  )
}
export function Risk({ level }: { level: Level }) {
  return (
    <span className={'risk ' + level}>
      <i />
      {level}
    </span>
  )
}
export function Severity({ value, onChange }: { value: Filter; onChange: (v: Filter) => void }) {
  return (
    <select
      aria-label="Severity"
      value={value}
      onChange={(e) => onChange(e.target.value as Filter)}
    >
      <option value="All">All severities</option>
      {severity.options.map((v) => (
        <option key={v}>{v}</option>
      ))}
    </select>
  )
}
export const date = (value: string) =>
  new Date(value).toLocaleString('en-GB', {
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  })
export const clock = (s: number) =>
  [Math.floor(s / 3600), Math.floor(s / 60) % 60, Math.floor(s) % 60]
    .map((n) => String(n).padStart(2, '0'))
    .join(':')
export function Detail({ event: e }: { event: EventData }) {
  const { prefs } = useApp()
  return (
    <div className="stack pad">
      <div className="row">
        <Risk level={e.risk.level} />
        <strong>Pothole</strong>
      </div>
      <h3>{e.location}</h3>
      <p>{e.risk.reason}</p>
      <dl>
        {Object.entries({
          Source: prefs.sim ? 'Simulation' : 'Detection service',
          Time: date(e.at),
          GPS: e.gps ? e.gps.lat.toFixed(5) + ', ' + e.gps.lng.toFixed(5) : 'Missing',
          Confidence: Math.round(e.confidence * 100) + '%',
          Track: e.tracking ? '#' + e.tracking.id : '—',
          Distance: e.depth
            ? e.depth.meters + ' m' + (e.depth.calibrated ? '' : ' (uncalibrated)')
            : 'Unknown',
        }).map(([k, v]) => (
          <div key={k}>
            <dt>{k}</dt>
            <dd>{v}</dd>
          </div>
        ))}
      </dl>
    </div>
  )
}
export function EventRow({ event: e, action }: { event: EventData; action?: ReactNode }) {
  const modal = useRef<HTMLDialogElement>(null)
  const [opened, open] = useState(false)
  return (
    <div className="event">
      <button
        className="event-main"
        onClick={() => {
          open(true)
          modal.current?.showModal()
        }}
      >
        <span className={'symbol ' + e.risk.level}>
          <TriangleAlert />
        </span>
        <span className="grow text-left">
          <b>{e.location}</b>
          <small>Pothole · {date(e.at)}</small>
        </span>
        <Risk level={e.risk.level} />
        <ChevronRight />
      </button>
      {action}
      <dialog ref={modal} onClose={() => open(false)} aria-label="Hazard details">
        <div className="panel-head">
          <h2>Hazard details</h2>
          <button aria-label="Close" className="icon" onClick={() => modal.current?.close()}>
            <X />
          </button>
        </div>
        {opened && <Detail event={e} />}
      </dialog>
    </div>
  )
}
export function Export({ data, name }: { data: unknown; name: string }) {
  const { prefs } = useApp()
  function save() {
    const source = prefs.sim ? 'simulation' : 'api'
    const url = URL.createObjectURL(
      new Blob([JSON.stringify({ version: 1, source, data }, null, 2)], {
        type: 'application/json',
      }),
    )
    const a = document.createElement('a')
    a.download = 'roadsense-' + source + '-' + name + '.json'
    a.href = url
    a.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }
  return (
    <button className="btn" onClick={save}>
      <Download />
      Export JSON
    </button>
  )
}
export function Toggle({
  label,
  checked,
  onChange,
}: {
  label: string
  checked: boolean
  onChange: (value: boolean) => void
}) {
  return (
    <label className="between">
      {label}
      <input
        type="checkbox"
        role="switch"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
      />
    </label>
  )
}
