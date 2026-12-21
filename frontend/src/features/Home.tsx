import { Link } from 'react-router-dom'
import {
  Activity,
  ArrowRight,
  Camera,
  Cpu,
  Navigation,
  Video,
  FileVideo,
  Wifi,
  Route,
} from 'lucide-react'
import { useApp } from '../app/state'
import { Panel, Empty, EventRow, clock, date } from '../shared/ui'
import { useDevices } from '../services/camera'
import Geo from '../shared/Geo'
export default function Home() {
  const { prefs, data, loading } = useApp()
  const devices = useDevices()
  const health = data?.health
  const items = [
    [Wifi, 'Connectivity', health?.status ?? (loading ? 'Checking' : 'Offline')],
    [Camera, 'Camera', devices?.length ? 'Available' : devices ? 'Unavailable' : 'Unknown'],
    [Cpu, 'Detector', health?.detector ?? 'Inactive'],
    [Navigation, 'GPS', prefs.sim ? 'Simulated' : health?.location ? 'Available' : 'Inactive'],
  ] as const
  return (
    <div className="dashboard">
      <section className="hero">
        <div className="kicker">
          <span />
          DRIVER ASSISTANCE
        </div>
        <h2>{prefs.sim ? 'Ready to drive' : health?.stream ? 'Live Drive' : 'Drive preview'}</h2>
        <p>
          {prefs.sim
            ? 'Simulate a drive or analyze a video.'
            : 'Preview your camera or review a recorded trip.'}
        </p>
        <div className="row">
          <Link className="btn primary" to="/drive">
            <Video />
            Live Drive <ArrowRight />
          </Link>
          <Link className="btn ghost" to="/video">
            <FileVideo />
            Analyze video
          </Link>
        </div>
      </section>
      <Panel title="System status" action={<Activity className="muted" />}>
        <div className="health">
          {items.map(([Icon, key, value]) => (
            <div key={key}>
              <Icon />
              {key}
              <b className={['online', 'Available'].includes(value) ? 'ok' : ''}>{value}</b>
            </div>
          ))}
        </div>
      </Panel>
      <Panel title="Recent hazards" link={['/alerts', 'View all']}>
        {data?.events.length ? (
          data.events.slice(0, 4).map((e) => <EventRow event={e} key={e.id} />)
        ) : (
          <Empty>No recent hazards.</Empty>
        )}
      </Panel>
      <Panel title="Hazard map" link={['/map', 'Open map']}>
        <Geo events={data?.events ?? []} mini />
      </Panel>
      <div className="span">
        <Panel title="Recent trips" link={['/trips', 'Trip history']}>
          {data?.trips.length ? (
            data.trips.slice(0, 3).map((t) => (
              <Link key={t.id} to={'/trips?id=' + t.id} className="trip">
                <Route />
                <span>
                  <b>{t.title}</b>
                  <small>{date(t.started)}</small>
                </span>
                <span>{clock(t.seconds)}</span>
                <span>{t.km === null ? '—' : t.km + ' km'}</span>
                <span>{t.events.length} hazards</span>
                <ArrowRight />
              </Link>
            ))
          ) : (
            <Empty>No recent trips.</Empty>
          )}
        </Panel>
      </div>
    </div>
  )
}
