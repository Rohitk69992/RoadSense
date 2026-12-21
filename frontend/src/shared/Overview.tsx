import { Link } from 'react-router-dom'
import { ArrowUpRight, Wifi, ScanLine } from 'lucide-react'
import { useApp } from '../app/state'
import { canAnalyze } from '../domain/contracts'
import { Panel } from './ui'

export function ServiceStatus() {
  const { health } = useApp()
  return (
    <Panel title="System status">
      <div className="health">
        <div>
          <Wifi />
          Backend
          <b>
            {health.data?.status ??
              (health.state === 'unconfigured' ? 'Not configured' : health.label)}
          </b>
        </div>
        <div>
          <ScanLine />
          Video inference
          <b>{canAnalyze(health.data) ? 'Ready' : health.data ? 'Unavailable' : 'Not connected'}</b>
        </div>
      </div>
      <Link to="/settings" className="text-link">
        Connection settings <ArrowUpRight />
      </Link>
    </Panel>
  )
}
export function VideoEntry() {
  return (
    <section className="video-entry">
      <svg
        className="print"
        viewBox="0 0 400 300"
        preserveAspectRatio="xMaxYMax slice"
        aria-hidden="true"
      >
        {Array.from({ length: 48 }, (_, i) => (
          <ellipse
            key={i}
            cx="320"
            cy="255"
            rx={12 + i * 9}
            ry={4 + i * 4.3}
            transform="rotate(-40 320 255)"
            stroke="currentColor"
            strokeWidth=".85"
            fill="none"
          />
        ))}
      </svg>
      <div>
        <h2>Live &amp; Recorded Analysis</h2>
        <p>
          Open your device camera for real-time detection, or preview a local MP4/WebM recording.
          Inference requires a connected backend service.
        </p>
      </div>
      <div className="row">
        <Link className="btn primary" to="/live">
          Open live detection <ArrowUpRight />
        </Link>
        <Link className="btn" to="/video" style={{ color: 'var(--white)', borderColor: 'var(--stroke-on-dark)' }}>
          Open video analysis <ArrowUpRight />
        </Link>
      </div>
    </section>
  )
}
