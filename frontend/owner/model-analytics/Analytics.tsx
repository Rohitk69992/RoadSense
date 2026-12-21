import { tempo, useQuality } from '../../src/app/motion'
import { useState } from 'react'
import { BarChart, Bar, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { archive, registry, comparable, metrics, type MetricKey, type Model } from './models'
import { Panel } from '../../src/shared/ui'
import { date } from '../../src/shared/format'
import { isFresh } from '../../src/api/client'
import './analytics.css'

// Data must be supplied by a future private host. No network or snapshot fallback.
export type AnalyticsSource = { kind: 'snapshot' | 'service'; payload: unknown }
const keys = Object.keys(metrics) as MetricKey[]
const fields: Record<string, (m: Model) => string | number | null | undefined> = {
  Lifecycle: (m) => m.status,
  'Model version': (m) => m.version,
  Dataset: (m) => m.dataset,
  'Evaluation dataset': (m) => m.evaluation?.dataset,
  Split: (m) => m.evaluation?.split,
  'Resolution (px)': (m) => m.evaluation?.resolution,
  Configuration: (m) => m.evaluation?.configuration,
  Evaluated: (m) => (m.evaluation?.evaluatedAt ? date(m.evaluation.evaluatedAt) : null),
  'Result source': (m) => m.evaluation?.sourceId,
  'Record updated': (m) => date(m.updatedAt),
  Compatibility: (m) =>
    m.deployment ? (m.deployment.compatible ? 'Compatible' : 'Incompatible') : null,
  'Deployment readiness': (m) =>
    m.deployment ? (m.deployment.ready ? 'Ready' : 'Not ready') : null,
  'Runtime adapter': (m) => m.deployment?.adapterId,
  Capabilities: (m) => m.deployment?.capabilities.join(', ') || undefined,
  'Rollback target': (m) =>
    m.deployment?.rollback
      ? m.deployment.rollback.id + ' · ' + m.deployment.rollback.version
      : null,
}
export default function Analytics({ source }: { source: AnalyticsSource }) {
  const still = useQuality() === 'reduced'
  const remote = source.kind === 'service' ? registry.safeParse(source.payload).data : undefined
  const snapshot = source.kind === 'snapshot' ? archive.safeParse(source.payload).data : undefined
  const [key, choose] = useState<MetricKey>('map50')
  const [id, select] = useState('')
  const catalog = remote?.catalog ?? snapshot?.catalog
  if (!catalog) return <p role="status">Registry unavailable.</p>
  if (remote && !isFresh(remote.asOf)) return <p role="status">Registry out of date.</p>
  const list = catalog.models
  const reference = list.find((m) => m.id === id) ?? list.find((m) => m.evaluation) ?? list[0]
  const results = list.flatMap((m) => {
    const value = m.evaluation?.metrics[key]
    if (value == null || !(m === reference || comparable(m, reference))) return []
    return [{ label: m.name, experiment: m.experimentId, value }]
  })
  return (
    <div className={still ? 'stack owner-grid' : 'stack owner-grid owner-build'}>
      {remote ? (
        <p>
          Model registry · {date(remote.asOf)} ·{' '}
          {catalog.active
            ? 'Active model ' + catalog.active.id + ' · ' + catalog.active.version
            : 'No active model reported'}
        </p>
      ) : (
        <div className="muted">
          <p>
            <b>Repository snapshot</b> · Generated {date(snapshot?.generatedAt)} · Live training and
            deployment status unavailable.
          </p>
          <p>
            {snapshot?.source} · Revision {snapshot?.revision.slice(0, 12)}
          </p>
        </div>
      )}
      {list.length ? (
        <>
          <Panel
            title="Experiment comparison"
            action={
              <div className="row">
                <select
                  aria-label="Reference experiment"
                  value={reference.id}
                  onChange={(e) => select(e.target.value)}
                >
                  {list.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.name} · {m.experimentId}
                    </option>
                  ))}
                </select>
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
              </div>
            }
          >
            <div className="pad">
              <p className="muted">
                Additional bars require matching dataset, split, resolution, protocol, configuration
                and hardware.
              </p>
              {results.length ? (
                <div
                  className={still ? undefined : 'owner-chart'}
                  key={key + reference.id}
                  style={{ '--chart-duration': tempo.chart + 'ms' } as React.CSSProperties}
                >
                  <ResponsiveContainer width="100%" height={Math.max(145, results.length * 70)}>
                    <BarChart data={results} layout="vertical" margin={{ right: 66 }}>
                      <CartesianGrid horizontal={false} stroke="var(--line)" />
                      <XAxis
                        type="number"
                        domain={[
                          0,
                          ['latency', 'fps', 'size', 'peakMemory', 'trainingSeconds'].includes(key)
                            ? 'auto'
                            : 1,
                        ]}
                        tick={{ fill: 'var(--muted)' }}
                      />
                      <YAxis
                        dataKey="label"
                        type="category"
                        width={98}
                        tick={{ fill: 'var(--ink)', fontSize: 12 }}
                      />
                      <Tooltip
                        labelFormatter={(label, payload) =>
                          String(label) + ' · ' + String(payload[0]?.payload.experiment ?? '')
                        }
                        contentStyle={{ background: 'var(--surface)' }}
                      />
                      <Bar
                        dataKey="value"
                        name={metrics[key]}
                        fill="var(--ink)"
                        barSize={24}
                        isAnimationActive={false}
                        label={{
                          position: 'right',
                          fill: 'var(--ink)',
                          fontSize: 12,
                          formatter: (v: unknown) => String(Number(Number(v).toPrecision(5))),
                        }}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <p className="empty" role="status">
                  No measured {metrics[key]} for this selection.
                </p>
              )}
            </div>
          </Panel>
          <Panel title="Model registry">
            <div className="table-scroll" role="region" aria-label="All model metrics" tabIndex={0}>
              <table>
                <thead>
                  <tr>
                    <th>Experiment</th>
                    {list.map((m) => (
                      <th scope="col" key={m.id}>
                        {m.name}
                        <small>{m.experimentId}</small>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(fields).map(([name, get]) => (
                    <tr key={name}>
                      <th scope="row">{name}</th>
                      {list.map((m) => (
                        <td key={m.id}>{get(m) ?? 'Unavailable'}</td>
                      ))}
                    </tr>
                  ))}
                  {keys.map((k) => (
                    <tr key={k} className={k === key ? 'highlight' : ''}>
                      <th scope="row">{metrics[k]}</th>
                      {list.map((m) => (
                        <td key={m.id}>{m.evaluation?.metrics[k] ?? 'Not reported'}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>
        </>
      ) : (
        <p role="status">No registered experiments.</p>
      )}
    </div>
  )
}
