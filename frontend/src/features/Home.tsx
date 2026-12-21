import { Link } from 'react-router-dom'
import { ArrowRight, Route } from 'lucide-react'
import { ServiceStatus, VideoEntry } from '../shared/Overview'
import { useApp } from '../app/state'
import { Panel, Empty, EventRow } from '../shared/ui'
import { clock, date } from '../shared/format'
import Geo from '../shared/Geo'
export default function Home() {
  const { overview } = useApp()
  const { events, trips } = overview.data ?? {}
  return (
    <div className="dashboard">
      <div className="overview-top">
        <VideoEntry />
        <ServiceStatus />
      </div>
      {overview.state === 'unconfigured' ? (
        <section className="directory">
          <h2>Road records</h2>
          <p className="muted">Connect a service to review hazards, sessions and notifications.</p>
          <Link to="/map">
            <span>Hazard map</span>Verified locations <ArrowRight />
          </Link>
          <Link to="/trips">
            <span>Trip history</span>Sessions and exports <ArrowRight />
          </Link>
          <Link to="/alerts">
            <span>Alert center</span>Notifications and preferences <ArrowRight />
          </Link>
        </section>
      ) : (
        <>
          <div className="overview-data">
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
          </div>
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
        </>
      )}
    </div>
  )
}
