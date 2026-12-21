import { useState, useMemo } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useApp } from '../app/state'
import Geo from '../shared/Geo'
import { Severity, Panel, Detail, Empty, Risk } from '../shared/ui'
import { title } from '../shared/format'
import type { Filter } from '../domain/contracts'
export default function MapPage() {
  const { overview } = useApp()
  const events = overview.data?.events
  const [filter, set] = useState<Filter>('All')
  const [params] = useSearchParams()
  const [id, select] = useState(params.get('id'))
  const list = useMemo(
    () => events?.filter((e) => filter === 'All' || filter === e.risk?.level) ?? [],
    [events, filter],
  )
  const current = list.find((e) => e.id === id)
  return (
    <div className="stack">
      <div className="columns">
        <div className="panel">
          {events ? (
            <Geo
              events={list}
              select={select}
              center={current?.gps?.verified ? current.gps : undefined}
            />
          ) : (
            <Empty available={false} />
          )}
        </div>
        <Panel title="Selected hazard">
          {current ? (
            <Detail event={current} />
          ) : (
            <Empty available={!!events}>
              {list.length ? 'Select a hazard to inspect its details.' : 'No matching hazards.'}
            </Empty>
          )}
        </Panel>
      </div>
      <Panel
        title="Map events"
        action={
          <Severity
            value={filter}
            onChange={(v) => {
              set(v)
              select(null)
            }}
          />
        }
      >
        <div className="scroll-list">
          {!list.length && <Empty available={!!events}>No matching hazards.</Empty>}
          {list.map((e) => (
            <button
              className="between line"
              key={e.id}
              aria-pressed={e === current}
              onClick={() => {
                select(e.id)
                window.scrollTo(0, 0)
              }}
            >
              {title(e)}
              {!e.gps?.verified && ' · No verified GPS'}
              <Risk level={e.risk?.level} />
            </button>
          ))}
        </div>
      </Panel>
    </div>
  )
}
