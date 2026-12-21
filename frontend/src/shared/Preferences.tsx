import { useState } from 'react'
import { useApp, useResource } from '../app/state'
import { notificationChange } from '../domain/contracts'
import { Toggle, Panel } from './ui'

export function Preferences() {
  const { prefs, update, api, health } = useApp()
  const enabled = health.data?.status === 'online' && health.data.capabilities.notifications
  const resource = useResource(prefs.origin, 'settings', api.settings, enabled)
  const config = resource.data?.notifications
  const [address, set] = useState('')
  const [message, notify] = useState('')
  const [busy, saving] = useState(false)
  const [buzzer, change] = useState<boolean>()
  return (
    <Panel title="Alert preferences">
      <div className="pad stack">
        <Toggle
          label="Unread indicators in this tab"
          checked={prefs.visual}
          onChange={(visual) => update({ visual })}
        />
        <hr />
        <h3>Notification service</h3>
        {!config ? (
          <p role="status">
            {!enabled
              ? 'Notification configuration unavailable'
              : resource.state === 'ready'
                ? 'Service not configured'
                : resource.label}
          </p>
        ) : (
          <form
            className="stack"
            onSubmit={async (e) => {
              e.preventDefault()
              const parsed = notificationChange.safeParse({ address: address || undefined, buzzer })
              if (!parsed.success) {
                notify('Enter a valid email address.')
                return
              }
              saving(true)
              notify('')
              try {
                const result = await api.configure(parsed.data)
                const confirmed = result.notifications
                if (
                  !confirmed ||
                  (address &&
                    (!confirmed.emailConfigured || !result.changed.includes('address'))) ||
                  (buzzer !== undefined &&
                    (!result.changed.includes('buzzer') || confirmed.buzzer !== buzzer))
                )
                  throw Error('Unconfirmed')
                resource.refresh()
                notify('Configuration confirmed by the service. Delivery is tracked separately.')
                set('')
                change(undefined)
              } catch {
                notify('Configuration could not be confirmed.')
              } finally {
                saving(false)
              }
            }}
          >
            <p>
              Email {config.emailConfigured ? 'configured' : 'not configured'} · Buzzer{' '}
              {config.buzzer ? 'enabled' : 'disabled'}
            </p>
            <Toggle
              label="External buzzer"
              checked={buzzer ?? config.buzzer}
              onChange={(v) => {
                change(v)
                notify('')
              }}
            />
            <label className="field">
              New notification email
              <input
                type="email"
                autoComplete="off"
                value={address}
                maxLength={254}
                onChange={(e) => {
                  set(e.target.value)
                  notify('')
                }}
              />
            </label>
            <p className="muted">
              Leave blank to keep the current address. Applying preferences does not send a message.
            </p>
            <button disabled={busy || (!address && buzzer === undefined)} className="btn">
              Apply preferences
            </button>
            <span role="status">{message}</span>
          </form>
        )}
      </div>
    </Panel>
  )
}
