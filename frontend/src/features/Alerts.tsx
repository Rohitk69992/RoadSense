import { motion, AnimatePresence } from 'motion/react'
import { reveal, useQuality } from '../app/motion'
import { useState } from 'react'
import { useApp } from '../app/state'
import type { Filter } from '../domain/contracts'
import { Severity, Panel, EventRow, Empty } from '../shared/ui'
import { date } from '../shared/format'
import { Preferences } from '../shared/Preferences'
export default function Alerts() {
  const { health, overview, api, prefs } = useApp()
  const still = useQuality(prefs.reduced) === 'reduced'
  const [filter, set] = useState<Filter>('All')
  const [error, fail] = useState('')
  const [pending, wait] = useState(false)
  const list = overview.data?.alerts?.filter(
    (a) => filter === 'All' || filter === a.event.risk?.level,
  )
  return (
    <div className="columns inbox">
      <Panel title="Notification history" action={<Severity value={filter} onChange={set} />}>
        {error && <p role="alert">{error}</p>}
        {list?.length ? (
          <AnimatePresence>
            {list.map((a, index) => (
              <motion.div
                key={a.id}
                className="notification"
                layout={still ? false : 'position'}
                {...(still ? {} : reveal(Math.min(index, 4), -12))}
              >
                <EventRow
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
              </motion.div>
            ))}
          </AnimatePresence>
        ) : (
          <div className="mail-empty">
            <Empty available={!!list}>No matching notifications.</Empty>
            {!list && (
              <p>
                Notification history requires a connected service. You can still change how unread
                alerts appear in this tab.
              </p>
            )}
          </div>
        )}
      </Panel>
      <Preferences />
    </div>
  )
}
