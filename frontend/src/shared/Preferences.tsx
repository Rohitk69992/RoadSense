import { useState, useEffect } from 'react'
import { useApp, useResource } from '../app/state'
import { notificationChange } from '../domain/contracts'
import { Toggle, Panel } from './ui'

import { hosted, call } from '../api/session'
export function Preferences() {
  const { prefs, update, api, health } = useApp()
  const enabled = health.data?.capabilities.notifications === true
  const resource = useResource(prefs.origin, 'settings', api.settings, enabled)
  const config = resource.data?.notifications
  const [token, code] = useState('')
  const [smtp, available] = useState(false)
  useEffect(() => {
    if (hosted)
      call('auth/me')
        .then((v) => available(v.smtp))
        .catch(() => available(false))
  }, [])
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
              label={hosted ? 'Audible live advisories' : 'External buzzer'}
              checked={buzzer ?? config.buzzer}
              onChange={(v) => {
                change(v)
                notify('')
              }}
            />
            {(!hosted || smtp) && (
              <>
                {hosted && (
                  <details>
                    <summary>Verify account email before enabling alerts</summary>
                    <button
                      type="button"
                      className="btn"
                      onClick={() =>
                        call('auth/challenge', 'POST')
                          .then(() => notify('Verification submitted. Check your account inbox.'))
                          .catch(() => notify('Verification unavailable.'))
                      }
                    >
                      Send verification code
                    </button>
                    <label className="field">
                      Code
                      <input value={token} onChange={(e) => code(e.target.value)} />
                    </label>
                    <button
                      type="button"
                      className="btn"
                      disabled={!token}
                      onClick={() =>
                        call('auth/confirm', 'POST', { token })
                          .then(() => {
                            notify('Address verified. Apply your account email below.')
                            code('')
                          })
                          .catch(() => notify('Code could not be verified.'))
                      }
                    >
                      Verify code
                    </button>
                  </details>
                )}
                <label className="field">
                  {hosted ? 'Verified account email' : 'New notification email'}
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
                  Leave blank to keep the current address. Applying preferences does not send a
                  message.
                </p>
                {config.emailConfigured && (
                  <button
                    type="button"
                    className="btn"
                    onClick={() =>
                      api
                        .configure({ address: null })
                        .then(() => resource.refresh())
                        .catch(() => notify('Could not disable email'))
                    }
                  >
                    Disable email
                  </button>
                )}
              </>
            )}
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
