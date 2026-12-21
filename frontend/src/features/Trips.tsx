import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { ChevronRight } from 'lucide-react'
import { useApp } from '../app/state'
import { Panel, Export, Empty, EventRow, clock, date } from '../shared/ui'
export default function Trips() {
  const { data } = useApp()
  const [params] = useSearchParams()
  const [id, set] = useState(params.get('id'))
  const [term, search] = useState('')
  const [filter, change] = useState('All trips')
  const [sort, order] = useState('Newest')
  const list = (data?.trips ?? [])
    .filter(
      (t) =>
        [t.title, t.id, date(t.started)]
          .join(' ')
          .toLowerCase()
          .includes(term.trim().toLowerCase()) &&
        (filter === 'All trips' || (filter === 'With hazards') === !!t.events.length),
    )
    .sort((a, b) =>
      sort === 'Longest'
        ? b.seconds - a.seconds
        : (sort === 'Oldest' ? 1 : -1) * a.started.localeCompare(b.started),
    )
  const current = list.find((t) => t.id === id) ?? list[0]
  return (
    <div className="stack">
      <div className="row">
        <input
          type="search"
          placeholder="Search trips or dates"
          aria-label="Search trips"
          value={term}
          onChange={(e) => search(e.target.value)}
        />
        <select aria-label="Filter trips" value={filter} onChange={(e) => change(e.target.value)}>
          <option>All trips</option>
          <option>With hazards</option>
          <option>Without hazards</option>
        </select>
        <select aria-label="Sort trips" value={sort} onChange={(e) => order(e.target.value)}>
          <option>Newest</option>
          <option>Oldest</option>
          <option>Longest</option>
        </select>
      </div>
      <div className="columns even">
        <Panel title="Driving sessions">
          {list.length ? (
            list.map((t) => (
              <button
                className="between line"
                key={t.id}
                aria-pressed={current === t}
                onClick={() => set(t.id)}
              >
                <span className="grow text-left">
                  <b>{t.title}</b>
                  <small>{date(t.started)}</small>
                </span>
                {clock(t.seconds)}
                <ChevronRight />
              </button>
            ))
          ) : (
            <Empty>No matching sessions.</Empty>
          )}
        </Panel>
        {current && (
          <Panel title={current.title} action={<Export name="trip" data={current} />}>
            <div className="pad">
              <dl>
                <div>
                  <dt>Started</dt>
                  <dd>{date(current.started)}</dd>
                </div>
                <div>
                  <dt>Duration</dt>
                  <dd>{clock(current.seconds)}</dd>
                </div>
                <div>
                  <dt>Distance</dt>
                  <dd>{current.km === null ? 'Unavailable' : current.km + ' km'}</dd>
                </div>
              </dl>
            </div>
            <h3 className="pad">Recorded hazards</h3>
            {current.events.length ? (
              current.events.map((e) => <EventRow key={e.id} event={e} />)
            ) : (
              <Empty>No recorded hazards.</Empty>
            )}
          </Panel>
        )}
      </div>
    </div>
  )
}
