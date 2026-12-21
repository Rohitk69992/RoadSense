import { useState } from 'react'
import { LocateFixed } from 'lucide-react'
import type { Point } from '../domain/contracts'
export function Locate({ onLocate }: { onLocate?: (p: Point) => void }) {
  const [message, set] = useState('')
  return (
    <div className="row">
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
            ({ coords }) => {
              set('Permission granted')
              onLocate?.({ lat: coords.latitude, lng: coords.longitude })
            },
            (err) => set(err.code === 1 ? 'Location permission denied' : 'GPS unavailable'),
            { timeout: 8000, maximumAge: 0 },
          )
        }}
      >
        <LocateFixed />
        {onLocate ? 'Center on me' : 'Check location permission'}
      </button>
      <span role="status">{message}</span>
    </div>
  )
}
