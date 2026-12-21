import { useMemo } from 'react'
import { useNavigate } from 'react-router-dom'
import type { EventData, Point } from '../domain/contracts'
import { Empty } from './ui'
import { title } from './format'
import LiveMap, { type MapPin } from './LiveMap'

export default function Geo({
  events,
  mini = false,
  select,
  center,
}: {
  events: EventData[]
  mini?: boolean
  select?: (id: string) => void
  center?: Point
}) {
  const navigate = useNavigate()
  const pins = useMemo<MapPin[]>(
    () =>
      events.flatMap((e) =>
        e.gps?.verified
          ? [
              {
                id: e.id,
                lat: e.gps.lat,
                lng: e.gps.lng,
                label: (e.risk?.level ?? 'Unassessed') + ' · ' + title(e),
                confidence: e.confidence,
                accuracyMeters: e.gps.accuracyMeters,
                timestamp: e.at,
                approximate: e.gps.source === 'associated',
                riskLevel: e.risk?.level ?? 'Unknown',
              },
            ]
          : [],
      ),
    [events],
  )
  const centerPoint = center
    ? {
        lat: center.lat,
        lng: center.lng,
        accuracyMeters: center.accuracyMeters ?? null,
        speedMps: null,
        headingDeg: null,
        observedAt: center.observedAt ?? new Date().toISOString(),
      }
    : null

  if (!pins.length && !centerPoint) {
    return <Empty>No verified hazard coordinates available.</Empty>
  }

  return (
    <LiveMap
      pins={pins}
      userPoint={centerPoint}
      mini={mini}
      requireConsent
      onSelectPin={(id) => (select ? select(id) : navigate('/map?id=' + id))}
    />
  )
}
