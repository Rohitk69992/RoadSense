import { Link } from 'react-router-dom'
import { Activity, ArrowRight, FileVideo, Wifi, Route, ScanLine } from 'lucide-react'
import { useApp } from '../app/state'
import { Panel, Empty, EventRow } from '../shared/ui'
import { clock, date } from '../shared/format'
import { canAnalyze } from '../domain/contracts'
import Geo from '../shared/Geo'
export default function Home() {
  const { health, overview } = useApp()
  const { events, trips } = overview.data ?? {}
  const items = [
    [
      Wifi,
      'Backend',
      health.data?.status ?? (health.state === 'unconfigured' ? 'Not configured' : health.label),
    ],
    [
      ScanLine,
      'Video inference',
      canAnalyze(health.data) ? 'Ready' : health.data ? 'Unavailable' : 'Not connected',
    ],
  ] as const
  return (
    <div className="dashboard">
      <section className="hero">
        <h2>Video Analysis</h2>
        <p>Preview a local recording. Processing requires a connected inference service.</p>
        <div className="row">
          <Link className="btn primary" to="/video">
            <FileVideo />
            Open video analysis
            <ArrowRight />
          </Link>
        </div>
      </section>
      <Panel title="System status" action={<Activity className="muted" />}>
        <div className="health">
          {items.map(([Icon, key, value]) => (
            <div key={key}>
              <Icon />
              {key}
              <b>{value}</b>
            </div>
          ))}
        </div>
      </Panel>
      <Panel title="Recent hazards" link={['/map', 'View all']}>
        {events?.length ? (
          events.slice(0, 4).map((e) => <EventRow event={e} key={e.id} />)
        ) : (
          <Empty available={!!events}>No recorded hazards.</Empty>
        )}
      </Panel>
      <Panel title="Hazard map" link={['/map', 'Open map']}>
        {events ? <Geo events={events} mini /> : <Empty available={false} />}
      </Panel>
      <div className="span">
        <Panel title="Recent trips" link={['/trips', 'Trip history']}>
          {trips?.length ? (
            trips.slice(0, 3).map((t) => (
              <Link key={t.id} to={'/trips?id=' + t.id} className="trip">
                <Route />
                <span>
                  <b>{t.title ?? t.id}</b>
                  <small>{date(t.started)}</small>
                </span>
                <span>{clock(t.seconds)}</span>
                <span>{t.km == null ? 'Distance unavailable' : t.km + ' km'}</span>
                <span>{t.events ? t.events.length + ' hazards' : 'Hazards unavailable'}</span>
                <ArrowRight />
              </Link>
            ))
          ) : (
            <Empty available={!!trips}>No recorded trips.</Empty>
          )}
        </Panel>
      </div>
    </div>
  )
}
