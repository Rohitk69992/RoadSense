import { useState } from 'react'
import { useApp } from '../app/state'
import { canAnalyze } from '../domain/contracts'
import { validOrigin } from '../api/client'
import { Toggle, Panel } from '../shared/ui'
import { Preferences } from '../shared/Preferences'
import { Locate } from '../services/location'
import { AccountPanel } from '../app/Access'
import { hosted } from '../api/session'
export default function Settings() {
  const { prefs, update, health, overview, refresh } = useApp()
  const [origin, set] = useState(prefs.origin)
  const [error, fail] = useState('')
  return (
    <div className="settings stack">
      <p className="muted">
        Browser preferences last until reload. Service settings require a connection.
      </p>
      <div className="columns even">
        <div className="stack">
          <Panel title="Video and location">
            <div className="stack pad">
              <p>Location checks stay on this device and are separate from hazard coordinates.</p>
              <label className="field">
                Display confidence threshold · {prefs.confidence}%
                <input
                  type="range"
                  min="0"
                  max="100"
                  value={prefs.confidence}
                  onChange={(e) => update({ confidence: Number(e.target.value) })}
                />
              </label>
              <Locate />
            </div>
          </Panel>
          <Panel title="Display and accessibility">
            <div className="pad stack">
              <Toggle
                label="Dark mode"
                checked={prefs.dark}
                onChange={(dark) => update({ dark })}
              />
              <Toggle
                label="Larger text"
                checked={prefs.large}
                onChange={(large) => update({ large })}
              />
              <Toggle
                label="Reduce motion"
                checked={prefs.reduced}
                onChange={(reduced) => update({ reduced })}
              />
            </div>
          </Panel>
          <Preferences />
        </div>
        <div className="stack">
          {hosted ? (
            <AccountPanel />
          ) : (
            <Panel title="API connection">
              <div className="pad stack">
                <label className="field">
                  FastAPI origin
                  <input value={origin} onChange={(e) => set(e.target.value)} type="url" />
                </label>
                <p className="muted">
                  Use a trusted HTTPS origin or local development server. Analysis uploads and
                  notification settings go to this address.
                </p>
                <button
                  className="btn"
                  onClick={() => {
                    if (!validOrigin(origin)) {
                      fail('Enter an origin without a path, credentials or query.')
                      return
                    }
                    fail('')
                    update({ origin })
                    if (origin === prefs.origin) refresh()
                  }}
                >
                  Connect to API
                </button>
                {prefs.origin && (
                  <button className="btn" onClick={() => update({ origin: '' })}>
                    Disconnect API
                  </button>
                )}
                {error && <p role="alert">{error}</p>}
              </div>
            </Panel>
          )}
          <Panel title="System diagnostics">
            <div className="pad stack">
              <dl>
                {Object.entries({
                  Service: health.data?.status ?? health.label,
                  Records: overview.label,
                  'Video analysis': canAnalyze(health.data) ? 'Ready' : 'Readiness unconfirmed',
                  'Secure context': window.isSecureContext ? 'Yes' : 'No',
                  Geolocation: navigator.geolocation ? 'Supported' : 'Unavailable',
                }).map(([label, value]) => (
                  <div key={label}>
                    <dt>{label}</dt>
                    <dd>{value}</dd>
                  </div>
                ))}
              </dl>
              <button className="btn" disabled={!prefs.origin} onClick={refresh}>
                Refresh status
              </button>
            </div>
          </Panel>
        </div>
      </div>
    </div>
  )
}
