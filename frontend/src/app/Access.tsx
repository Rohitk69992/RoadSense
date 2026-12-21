import { useState, useEffect, createContext, useContext, type ReactNode } from 'react'
import { useLocation } from 'react-router-dom'
import { z } from 'zod'
import { hosted, identity, call, RequestError } from '../api/session'
import { Brand } from '../shared/Brand'
type Account = z.infer<typeof identity>
const AccountContext = createContext<Account | null>(null)

export function Access({ children }: { children: ReactNode }) {
  const { pathname } = useLocation()
  const [account, set] = useState<Account | null>()
  const [error, fail] = useState('')
  const [busy, wait] = useState(false)
  const [mode, choose] = useState('Sign in')
  const publicPage = !hosted || pathname === '/'
  useEffect(() => {
    if (publicPage) return
    const abort = new AbortController()
    const expired = () => set(null)
    window.addEventListener('session-ended', expired)
    call('auth/me', 'GET', undefined, abort.signal)
      .then((r) => set(identity.parse(r)))
      .catch((e) => {
        if (abort.signal.aborted) return
        if (!(e instanceof RequestError && e.status === 401))
          fail('Could not restore your session. Check your connection.')
        set(null)
      })
    return () => {
      abort.abort()
      window.removeEventListener('session-ended', expired)
    }
  }, [publicPage])
  if (publicPage || account)
    return <AccountContext.Provider value={account ?? null}>{children}</AccountContext.Provider>
  if (account === undefined)
    return (
      <p className="pad" role="status">
        Checking session…
      </p>
    )
  return (
    <main className="access stack">
      <Brand />
      <section className="panel pad stack">
        <h1>{mode}</h1>
        <form
          className="stack"
          onSubmit={async (e) => {
            e.preventDefault()
            const data = Object.fromEntries(new FormData(e.currentTarget))
            wait(true)
            fail('')
            try {
              if (mode === 'Request code') {
                await call('auth/recover', 'POST', data)
                choose('Reset password')
                fail('If eligible, check your inbox for a code.')
                return
              }
              if (mode === 'Reset password') {
                await call('auth/reset', 'POST', data)
                choose('Sign in')
                return
              }
              if (mode === 'Create account') await call('auth/register', 'POST', data)
              set(identity.parse(await call('auth/login', 'POST', data)))
            } catch (e) {
              fail(e instanceof RequestError ? e.message : 'Connection failed. Retry when online.')
            } finally {
              wait(false)
            }
          }}
        >
          {mode !== 'Reset password' ? (
            <label className="field">
              Email
              <input type="email" autoComplete="email" required name="email" />
            </label>
          ) : (
            <label className="field">
              Recovery code
              <input name="token" required />
            </label>
          )}
          {mode !== 'Request code' && (
            <label className="field">
              Passphrase · 15 characters minimum
              <input
                type="password"
                name="password"
                minLength={15}
                maxLength={256}
                required
                autoComplete={mode === 'Sign in' ? 'current-password' : 'new-password'}
              />
            </label>
          )}
          <button disabled={busy} className="btn primary">
            {mode}
          </button>
          {error && <p role="alert">{error}</p>}
        </form>
        <div className="row">
          {['Sign in', 'Create account', 'Request code', 'Reset password']
            .filter((x) => x !== mode)
            .map((x) => (
              <button
                className="text-link"
                key={x}
                disabled={busy}
                onClick={() => {
                  choose(x)
                  fail('')
                }}
              >
                {x}
              </button>
            ))}
        </div>
      </section>
    </main>
  )
}

export function AccountPanel() {
  const account = useContext(AccountContext)
  const [sessions, show] = useState<{ id: string; device: string; current: boolean }[]>([])
  const [error, fail] = useState('')
  useEffect(() => {
    if (account)
      call('sessions')
        .then(show)
        .catch(() => fail('Session list unavailable'))
  }, [account])
  async function run(path: string, method = 'POST', body?: unknown) {
    try {
      await call(path, method, body)
      location.reload()
    } catch (e) {
      fail(e instanceof RequestError ? e.message : 'Connection failed')
    }
  }
  if (!account) return null
  return (
    <section className="panel pad stack">
      <h2>Account</h2>
      <p>{account.email}</p>
      {account.workspace && (
        <a className="btn" href={account.workspace}>
          Open private workspace
        </a>
      )}
      <button className="btn" onClick={() => run('auth/logout')}>
        Sign out
      </button>
      {sessions.map((s) => (
        <div key={s.id}>
          {s.current ? 'This session' : s.device}{' '}
          {!s.current && (
            <button className="btn" onClick={() => run('sessions/' + s.id, 'DELETE')}>
              Revoke
            </button>
          )}
        </div>
      ))}
      <details>
        <summary>Change passphrase or delete account</summary>
        <form
          className="stack"
          onSubmit={(e) => {
            e.preventDefault()
            const { password, replacement } = Object.fromEntries(new FormData(e.currentTarget))
            if ((e.nativeEvent as SubmitEvent).submitter?.id === 'erase') {
              if (confirm('Permanently delete this account and its records?'))
                void run('users/me', 'DELETE', { password })
            } else if (replacement) void run('auth/password', 'POST', { password, replacement })
            else fail('Enter a new passphrase.')
          }}
        >
          <label className="field">
            Current passphrase
            <input type="password" name="password" required autoComplete="current-password" />
          </label>
          <label className="field">
            New passphrase
            <input type="password" name="replacement" minLength={15} autoComplete="new-password" />
          </label>
          <button className="btn">Change passphrase and sign out</button>
          {!account.workspace && (
            <button id="erase" className="btn">
              Delete account
            </button>
          )}
        </form>
      </details>
      <p>
        {account.smtp
          ? 'Email alerts can use your account address.'
          : 'Email alerts and recovery are unavailable.'}
      </p>
      {error && <p role="alert">{error}</p>}
    </section>
  )
}
