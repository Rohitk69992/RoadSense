import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import L from 'leaflet'
import 'leaflet.markercluster'
import 'leaflet/dist/leaflet.css'
import 'leaflet.markercluster/dist/MarkerCluster.css'
import 'leaflet.markercluster/dist/MarkerCluster.Default.css'
import type { EventData, Point } from '../domain/contracts'
import { Empty } from './ui'
import { title } from './format'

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
  const node = useRef<HTMLDivElement>(null)
  const [error, setError] = useState(false)
  const navigate = useNavigate()
  const [consent, allow] = useState(false)
  const available =
    events.some((e) => e.gps?.verified) || events.some((e) => e.observer) || !!center
  useEffect(() => {
    if (!consent || !node.current || !available) return
    setError(false)
    const map = L.map(node.current, {
      zoomControl: !mini,
      scrollWheelZoom: !mini,
      zoomAnimation: false,
      fadeAnimation: false,
      maxZoom: 19,
    })
    map.attributionControl.setPrefix(false)
    const layer = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution:
        '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    })
    layer
      .on('tileerror', () => setError(true))

      .addTo(map)
    const points: L.LatLngExpression[] = []
    const group = L.markerClusterGroup({
      animate: false,
      maxClusterRadius: mini ? 26 : 44,
      showCoverageOnHover: false,
    })
    events.forEach((e) => {
      if (e.observer) {
        points.push(e.observer)
        const pin = L.circleMarker(e.observer, { radius: 7, color: '#137bc0' }).bindTooltip(
          'Observer · accuracy ±' + Math.round(e.observer.accuracyMeters ?? 0) + ' m',
        )
        pin.on('click', () => select?.(e.id))
        group.addLayer(pin)
        return
      }
      if (!e.gps?.verified) return
      points.push(e.gps)
      const level = e.risk?.level ?? 'Unknown'
      const icon = L.divIcon({
        className: 'pin ' + level,
        html: level === 'Unknown' ? '?' : level[0],
        iconSize: [26, 26],
      })
      const marker = L.marker(e.gps, { icon, title: level + ' risk · ' + title(e) })
      marker.on('click', () => (select ? select(e.id) : navigate('/map?id=' + e.id)))
      group.addLayer(marker)
    })
    if (center) {
      map.setView(center, 15)
      if (!center.verified)
        L.circle(center, { radius: center.accuracyMeters ?? 0 })
          .bindTooltip('Device accuracy')
          .addTo(map)
    } else map.fitBounds(L.latLngBounds(points), { padding: [25, 25], maxZoom: 16 })
    map.addLayer(group)
    const observer = new ResizeObserver(() => map.invalidateSize())
    observer.observe(node.current)
    return () => {
      observer.disconnect()
      map.remove()
    }
  }, [events, available, mini, select, center, navigate, consent])
  if (!available) return <Empty>No verified hazard coordinates available.</Empty>
  if (!consent)
    return (
      <div className="empty stack">
        <p>Loading map tiles shares the viewed area with OpenStreetMap.</p>
        <button className="btn" onClick={() => allow(true)}>
          Load map
        </button>
      </div>
    )
  return (
    <div className={'geo ' + (mini ? 'mini' : '')}>
      <div ref={node} role="region" aria-label="Hazard locations" />
      {error && (
        <span className="map-error" role="status">
          Map tiles unavailable
        </span>
      )}
    </div>
  )
}
