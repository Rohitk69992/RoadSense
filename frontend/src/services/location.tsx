import { useState } from 'react'
import { LocateFixed } from 'lucide-react'
export function Locate() {
  const [message, set] = useState('Location not checked')
  return (
    <div className="stack">
      <button
        className="btn"
        disabled={message === 'Locating…'}
        onClick={() => {
          if (!navigator.geolocation) {
            set('Location unavailable')
            return
          }
          set('Locating…')
          navigator.geolocation.getCurrentPosition(
            (p) =>
              set(
                'Device position obtained at ' +
                  new Date(p.timestamp).toLocaleTimeString() +
                  '. Coordinates discarded.',
              ),
            (err) =>
              set(err.code === 1 ? 'Location permission denied' : 'Device location unavailable'),
            { timeout: 8000, maximumAge: 0 },
          )
        }}
      >
        <LocateFixed />
        Check device location
      </button>
      <span role="status">{message}</span>
    </div>
  )
}
