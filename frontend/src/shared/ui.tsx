import { useState, useRef, type ReactNode } from 'react'
import { ArrowUpRight, ChevronRight, Download, TriangleAlert, X } from 'lucide-react'
import { Link } from 'react-router-dom'
import { severity, type Filter, type EventData, type Level } from '../domain/contracts'
import { date, title, position, distance, confidence } from './format'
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
export function Empty({
  children,
  available = true,
}: {
  children?: ReactNode
  available?: boolean
}) {
  const { overview } = useApp()
  return (
    <p className="empty" role="status">
      {overview.state !== 'ready'
        ? overview.label
        : !available
          ? 'Records unavailable'
          : (children ?? 'No records available.')}
    </p>
  )
}
export function Risk({ level }: { level?: Level }) {
  if (!level) return <span className="muted">Risk unavailable</span>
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
export function Detail({ event: e }: { event: EventData }) {
  return (
    <div className="stack pad">
      <div className="row">
        <Risk level={e.risk?.level} />
        <strong>Pothole</strong>
      </div>
      <h3>{title(e)}</h3>
      <p>{e.risk?.reason}</p>
      <dl>
        {Object.entries({
          Source: e.source + ' · ' + e.sourceId,
          Time: date(e.at),
          GPS: position(e),
          Confidence: confidence(e.confidence),
          Track: e.tracking ? '#' + e.tracking.id : '—',
          Distance: distance(e),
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
        <span className={'symbol ' + (e.risk?.level ?? 'Unknown')}>
          <TriangleAlert />
        </span>
        <span className="grow text-left">
          <b>{title(e)}</b>
          <small>Pothole · {date(e.at)}</small>
        </span>
        <Risk level={e.risk?.level} />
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
  function save() {
    const source = 'api'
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
