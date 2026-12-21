import { useState } from 'react'
import { BarChart, Bar, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { metrics, type MetricKey } from '../domain/contracts'
import { Panel, Empty } from '../shared/ui'
import { useApp } from '../app/state'
const keys = Object.keys(metrics) as MetricKey[]
export default function Analytics() {
  const { data, prefs } = useApp()
  const [key, choose] = useState<MetricKey>('map50')
  const list = data?.models ?? []
  if (!list.length) return <Empty>No experiments registered.</Empty>
  const results = list.flatMap((m) => {
    const metric = m.metrics[key]
    return metric && 'value' in metric
      ? [{ label: m.name + ' · ' + metric.kind, value: metric.value }]
      : []
  })
  return (
    <div className="stack">
      {prefs.sim && (
        <p className="muted">
          Repository snapshot · Measured values come from the local validation report. Model
          selection is pending.
        </p>
      )}
      <Panel
        title="Experiment comparison"
        action={
          <select
            aria-label="Metric"
            value={key}
            onChange={(e) => choose(e.target.value as MetricKey)}
          >
            {keys.map((k) => (
              <option key={k} value={k}>
                {metrics[k]}
              </option>
            ))}
          </select>
        }
      >
        {results.length ? (
          <div className="pad">
            <ResponsiveContainer width="100%" height={Math.max(145, results.length * 64)}>
              <BarChart data={results} layout="vertical" margin={{ right: 64 }}>
                <CartesianGrid horizontal={false} stroke="var(--line)" />
                <XAxis
                  type="number"
                  domain={[0, ['latency', 'fps', 'size'].includes(key) ? 'auto' : 1]}
                  tick={{ fill: 'var(--muted)' }}
                />
                <YAxis
                  dataKey="label"
                  type="category"
                  width={110}
                  tick={{ fill: 'var(--ink)', fontSize: 12 }}
                />
                <Tooltip contentStyle={{ background: 'var(--surface)' }} />
                <Bar
                  dataKey="value"
                  name={metrics[key]}
                  fill="#ff7038"
                  barSize={24}
                  isAnimationActive={false}
                  label={{ position: 'right', fill: 'var(--ink)', fontSize: 12 }}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <Empty>No results reported for {metrics[key]}.</Empty>
        )}
      </Panel>
      <Panel title="Model registry">
        <div className="table-scroll" role="region" aria-label="All model metrics" tabIndex={0}>
          <table>
            <thead>
              <tr>
                <th>Metric</th>
                {list.map((m) => (
                  <th key={m.id}>
                    {m.name}
                    <small>{m.id}</small>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {(['status', 'dataset', 'split', 'source'] as const).map((k) => (
                <tr key={k}>
                  <th>{k}</th>
                  {list.map((m) => (
                    <td key={m.id}>{m[k]}</td>
                  ))}
                </tr>
              ))}
              {keys.map((k) => (
                <tr key={k} className={k === key ? 'highlight' : ''}>
                  <th>{metrics[k]}</th>
                  {list.map((m) => {
                    const value = m.metrics[k]
                    return (
                      <td key={m.id}>
                        {value && 'value' in value ? (
                          <>
                            <b>{value.value}</b>
                            <small>{value.kind}</small>
                          </>
                        ) : (
                          (value?.kind ?? (m.status === 'Complete' ? 'Unavailable' : 'Pending'))
                        )}
                      </td>
                    )
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  )
}
