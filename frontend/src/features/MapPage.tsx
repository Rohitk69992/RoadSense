import { useState, useMemo } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useApp } from '../app/state'
import Geo from '../shared/Geo'
import { Severity, Panel, Detail, Empty, Risk } from '../shared/ui'
import { Locate } from '../services/location'
import type { Filter, Point } from '../domain/contracts'
export default function MapPage() {
  const { data, prefs } = useApp()
  const [filter, set] = useState<Filter>('All')
  const [params] = useSearchParams()
  const [id, select] = useState(params.get('id'))
  const [center, locate] = useState<Point>()
  const list = useMemo(
    () => data?.events.filter((e) => filter === 'All' || filter === e.risk.level) ?? [],
    [data, filter],
  )
  const current = list.find((e) => e.id === id) ?? list[0]
  return (
    <div className="stack">
      <div className="between">
        <Severity
          value={filter}
          onChange={(v) => {
            set(v)
            locate(undefined)
          }}
        />
        {prefs.sim ? <p>Simulated locations · Bengaluru</p> : <Locate onLocate={locate} />}
      </div>
      <div className="columns">
        <div className="panel">
          <Geo events={list} select={select} center={center} />
        </div>
        <Panel title="Selected hazard">
          {current ? <Detail event={current} /> : <Empty>No matching hazards.</Empty>}
        </Panel>
      </div>
      <Panel
        title="Map events"
        action={<span>{list.filter((e) => !e.gps).length} missing GPS</span>}
      >
        <div className="scroll-list">
          {list.map((e) => (
            <button
              className="between line"
              key={e.id}
              onClick={() => {
                select(e.id)
                locate(e.gps ?? undefined)
                window.scrollTo(0, 0)
              }}
            >
              {e.location}
              {!e.gps && ' · Missing GPS'}
              <Risk level={e.risk.level} />
            </button>
          ))}
        </div>
      </Panel>
    </div>
  )
}
