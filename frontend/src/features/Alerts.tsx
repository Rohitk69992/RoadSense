import { useState } from 'react'
import { useApp } from '../app/state'
import type { Filter } from '../domain/contracts'
import { Severity, Panel, EventRow, Empty } from '../shared/ui'
import { Preferences } from '../shared/Preferences'
export default function Alerts() {
  const { data, api, refresh } = useApp()
  const [filter, set] = useState<Filter>('All')
  const [error, fail] = useState('')
  const list = data?.events.filter((e) => filter === 'All' || filter === e.risk.level)
  return (
    <div className="columns">
      <Panel title="Hazard history" action={<Severity value={filter} onChange={set} />}>
        {error && <p role="alert">{error}</p>}
        {list?.length ? (
          list.map((e) => {
            const a = data?.alerts.find((a) => a.eventId === e.id)
            return (
              <EventRow
                key={e.id}
                event={e}
                action={
                  a && (
                    <div className="ack">
                      <small>Delivery · {a.delivery}</small>
                      {a.acknowledged ? (
                        <b>Acknowledged</b>
                      ) : (
                        <button
                          className="text-link"
                          onClick={async () => {
                            fail('')
                            try {
                              await api.acknowledge(e.id)
                              refresh()
                            } catch {
                              fail('Acknowledgement failed. Try again.')
                            }
                          }}
                        >
                          Acknowledge
                        </button>
                      )}
                    </div>
                  )
                }
              />
            )
          })
        ) : (
          <Empty>No matching alerts.</Empty>
        )}
      </Panel>
      <Preferences />
    </div>
  )
}
