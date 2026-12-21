import { useState } from 'react'
import { useApp } from '../app/state'
import { email } from '../domain/contracts'
import { Toggle, Panel } from './ui'
export function Preferences() {
  const { prefs, update, api, data } = useApp()
  const [address, set] = useState('')
  const [message, notify] = useState('')
  const [busy, saving] = useState(false)
  return (
    <Panel title="Alert preferences">
      <div className="pad stack">
        <Toggle
          label="Visual warnings"
          checked={prefs.visual}
          onChange={(visual) => update({ visual })}
        />
        <Toggle
          label="Audio warnings"
          checked={prefs.audio}
          onChange={(audio) => update({ audio })}
        />
        <hr />
        <h3>Notification service</h3>
        <p className="muted">
          {prefs.sim
            ? 'Simulated settings only. No messages will be sent.'
            : 'Apply to ' + prefs.origin + '. Leave the address empty to disable email.'}
        </p>
        <form
          className="stack"
          onSubmit={async (e) => {
            e.preventDefault()
            if (address && !email.safeParse(address).success) {
              notify('Enter a valid email address.')
              return
            }
            saving(true)
            try {
              await api.configure(address || null, prefs.buzzer)
              notify(
                prefs.sim
                  ? 'Configuration validated in simulation.'
                  : 'Notification settings applied.',
              )
              set('')
            } catch {
              notify('Unable to apply notification settings.')
            } finally {
              saving(false)
            }
          }}
        >
          <Toggle
            label="External buzzer"
            checked={prefs.buzzer}
            onChange={(buzzer) => {
              update({ buzzer })
              notify('')
            }}
          />
          <label className="field">
            Email for hazard alerts
            <input
              type="email"
              autoComplete="off"
              placeholder="name@example.com"
              value={address}
              maxLength={254}
              onChange={(e) => {
                set(e.target.value)
                notify('')
              }}
            />
          </label>
          <button disabled={busy || !data} className="btn">
            {prefs.sim ? 'Validate settings' : 'Apply notifications'}
          </button>
          <span role="status">{message}</span>
        </form>
      </div>
    </Panel>
  )
}
