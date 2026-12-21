import { useState } from 'react'
import { useApp } from '../app/state'
import type { Filter } from '../domain/contracts'
import { Severity, Panel, EventRow, Empty } from '../shared/ui'
import { date } from '../shared/format'
import { Preferences } from '../shared/Preferences'
export default function Alerts() {
  const { health, overview, api } = useApp()
  const [filter, set] = useState<Filter>('All')
  const [error, fail] = useState('')
  const [pending, wait] = useState(false)
  const list = overview.data?.alerts?.filter(
    (a) => filter === 'All' || filter === a.event.risk?.level,
  )
  return (
    <div className="columns">
      <Panel title="Notification history" action={<Severity value={filter} onChange={set} />}>
        {error && <p role="alert">{error}</p>}
        {list?.length ? (
          list.map((a) => (
            <EventRow
              key={a.id}
              event={a.event}
              action={
                <div className="ack">
                  <small>
                    {date(a.createdAt)} · {a.channel} · {a.delivery ?? 'Delivery unknown'}
                  </small>
                  {a.acknowledged === true ? (
                    <b>Acknowledged</b>
                  ) : a.acknowledged === false && health.data?.capabilities.acknowledgement ? (
                    <button
                      className="text-link"
                      disabled={pending}
                      onClick={async () => {
                        fail('')
                        wait(true)
                        try {
                          await api.acknowledge(a.id)
                          overview.refresh()
                        } catch {
                          fail('Acknowledgement failed. Try again.')
                        } finally {
                          wait(false)
                        }
                      }}
                    >
                      Acknowledge
                    </button>
                  ) : null}
                </div>
              }
            />
          ))
        ) : (
          <Empty available={!!list}>No matching notifications.</Empty>
        )}
      </Panel>
      <Preferences />
    </div>
  )
}
