import { frame, type Frame } from '../domain/contracts'
export function subscribe(
  origin: string,
  id: string,
  receive: (f: Frame | null) => void,
  status: (s: string) => void,
) {
  let closed = false,
    retries = 0,
    ws: WebSocket | undefined,
    timer: number,
    stale: number
  let lastAt = 0
  const connect = () => {
    status(retries ? 'Reconnecting' : 'Connecting')
    const retry = () => {
      if (closed) return
      clearTimeout(stale)
      receive(null)
      status('Disconnected')
      if (retries < 5) timer = window.setTimeout(connect, Math.min(1000 * 2 ** retries++, 16000))
    }
    try {
      ws = new WebSocket(origin.replace(/^http/, 'ws') + '/api/v1/sessions/' + id + '/events')
    } catch {
      retry()
      return
    }
    const socket = ws
    const reset = () => {
      clearTimeout(stale)
      stale = window.setTimeout(() => {
        receive(null)
        socket.close()
      }, 3000)
    }
    reset()
    socket.onclose = retry
    socket.onerror = () => socket.close()
    socket.onmessage = (e) => {
      if (closed || typeof e.data !== 'string' || e.data.length > 128000) return
      try {
        const f = frame.parse(JSON.parse(e.data))
        const at = Date.parse(f.at)
        if (f.sessionId !== id || at < lastAt || Math.abs(Date.now() - at) > 3000) return
        lastAt = at
        retries = 0
        reset()
        status('Connected')
        receive(f)
      } catch {
        socket.close(4000, 'Invalid frame')
      }
    }
  }
  connect()
  return () => {
    closed = true
    clearTimeout(timer)
    clearTimeout(stale)
    ws?.close()
  }
}
