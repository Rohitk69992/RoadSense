import { useState } from 'react'
import { useApp } from '../app/state'
import { validOrigin } from '../api/client'
import { Toggle, Panel } from '../shared/ui'
import { Preferences } from '../shared/Preferences'
import { CameraSelect } from '../shared/CameraSelect'
import { Locate } from '../services/location'
export default function Settings() {
  const { prefs, update, data, refresh, loading } = useApp()
  const [origin, set] = useState(prefs.origin)
  const [error, fail] = useState('')
  return (
    <div className="stack">
      <p className="muted">
        Browser preferences last until reload. Service settings require a connection.
      </p>
      <div className="columns even">
        <div className="stack">
          <Panel title="Camera and detection">
            <div className="stack pad">
              <CameraSelect />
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
          <Panel title="API connection">
            <div className="pad stack">
              {import.meta.env.DEV && (
                <Toggle
                  label="Development simulation"
                  checked={prefs.sim}
                  onChange={(sim) => update({ sim })}
                />
              )}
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
                  update({ origin, sim: false })
                  if (!prefs.sim && origin === prefs.origin) refresh()
                }}
              >
                Connect to API
              </button>
              {error && <p role="alert">{error}</p>}
            </div>
          </Panel>
          <Panel title="System diagnostics">
            <div className="pad stack">
              <dl>
                {Object.entries({
                  Service: loading ? 'Checking' : (data?.health.status ?? 'Offline'),
                  Source: prefs.sim ? 'Simulation' : 'FastAPI',
                  Detector: data?.health.detector ?? 'Inactive',
                  'Secure context': window.isSecureContext ? 'Yes' : 'No',
                  'Camera API': navigator.mediaDevices ? 'Supported' : 'Unavailable',
                  Geolocation: navigator.geolocation ? 'Supported' : 'Unavailable',
                  'Event stream': data?.health.stream ? 'Available' : 'Unavailable',
                }).map(([label, value]) => (
                  <div key={label}>
                    <dt>{label}</dt>
                    <dd>{value}</dd>
                  </div>
                ))}
              </dl>
              <button className="btn" onClick={refresh}>
                Refresh status
              </button>
            </div>
          </Panel>
        </div>
      </div>
    </div>
  )
}
