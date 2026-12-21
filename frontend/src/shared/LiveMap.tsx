import { useEffect, useMemo, useRef, useState } from 'react'
import * as maplibregl from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
import { Compass, Layers, LocateFixed, Minus, Plus } from 'lucide-react'
import type { LiveHazardObservation, LiveRoutePoint } from '../domain/liveContracts'

type GeoJsonFeature = {
  type: 'Feature'
  properties: Record<string, string | number | boolean | null>
  geometry:
    | { type: 'Point'; coordinates: [number, number] }
    | { type: 'LineString'; coordinates: [number, number][] }
    | { type: 'Polygon'; coordinates: [number, number][][] }
}
type GeoJsonCollection = { type: 'FeatureCollection'; features: GeoJsonFeature[] }

function accuracyPolygon(lat: number, lng: number, meters: number, steps = 40): GeoJsonFeature {
  const radLat = (lat * Math.PI) / 180
  const mPerDegLat = 111_132.92
  const mPerDegLng = Math.max(1, 111_412.84 * Math.cos(radLat))
  const coords: [number, number][] = []
  for (let i = 0; i <= steps; i++) {
    const theta = (i / steps) * Math.PI * 2
    coords.push([
      lng + (Math.cos(theta) * meters) / mPerDegLng,
      lat + (Math.sin(theta) * meters) / mPerDegLat,
    ])
  }
  return {
    type: 'Feature',
    properties: {},
    geometry: { type: 'Polygon', coordinates: [coords] },
  }
}

export type MapPin = {
  id: string
  lat: number
  lng: number
  label: string
  confidence?: number | null
  accuracyMeters?: number | null
  timestamp?: string | null
  approximate?: boolean
  riskLevel?: string | null
}

export default function LiveMap({
  pins,
  route = [],
  userPoint = null,
  onSelectPin,
  mini = false,
  requireConsent = true,
  emptyMessage = 'No verified coordinates available yet.',
}: {
  pins: MapPin[]
  route?: LiveRoutePoint[]
  userPoint?: LiveRoutePoint | null
  onSelectPin?: (id: string) => void
  mini?: boolean
  requireConsent?: boolean
  emptyMessage?: string
}) {
  const containerRef = useRef<HTMLDivElement>(null)
  const mapRef = useRef<maplibregl.Map | null>(null)
  const markersRef = useRef<maplibregl.Marker[]>([])
  const userMarkerRef = useRef<maplibregl.Marker | null>(null)

  const [consent, setConsent] = useState(!requireConsent)
  const [follow, setFollow] = useState(true)
  const [pitch3D, setPitch3D] = useState(false)
  const [tileError, setTileError] = useState(false)
  const [fallbackMode, setFallbackMode] = useState(false)
  const [mapReady, setMapReady] = useState(false)
  const [mapMounted, setMapMounted] = useState(false)

  const hasData = pins.length > 0 || route.length > 0 || !!userPoint

  const routeGeoJson = useMemo<GeoJsonCollection>(
    () => ({
      type: 'FeatureCollection',
      features:
        route.length >= 2
          ? [
              {
                type: 'Feature',
                properties: {},
                geometry: {
                  type: 'LineString',
                  coordinates: route.map((p) => [p.lng, p.lat]),
                },
              },
            ]
          : [],
    }),
    [route],
  )

  const accuracyGeoJson = useMemo<GeoJsonCollection>(
    () => ({
      type: 'FeatureCollection',
      features:
        userPoint && userPoint.accuracyMeters != null && userPoint.accuracyMeters > 0
          ? [accuracyPolygon(userPoint.lat, userPoint.lng, userPoint.accuracyMeters)]
          : [],
    }),
    [userPoint],
  )

  const clusterGeoJson = useMemo<GeoJsonCollection>(
    () => ({
      type: 'FeatureCollection',
      features: pins.map((p) => ({
        type: 'Feature',
        properties: {
          id: p.id,
          label: p.label,
          riskLevel: p.riskLevel ?? 'Unassessed',
          confidence: p.confidence ?? null,
          approximate: !!p.approximate,
        },
        geometry: { type: 'Point', coordinates: [p.lng, p.lat] },
      })),
    }),
    [pins],
  )

  // Mount MapLibre GL JS instance once consent is granted and coordinates exist
  useEffect(() => {
    if (!consent || !hasData || !containerRef.current || mapRef.current) return
    setTileError(false)

    const initialCenter: [number, number] = userPoint
      ? [userPoint.lng, userPoint.lat]
      : pins.length
        ? [pins[0].lng, pins[0].lat]
        : [route[0].lng, route[0].lat]

    let map: maplibregl.Map | null = null
    try {
      map = new maplibregl.Map({
        container: containerRef.current,
        style: {
          version: 8,
          sources: {
            osm: {
              type: 'raster',
              tiles: ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'],
              tileSize: 256,
              maxzoom: 19,
              attribution: '© OpenStreetMap contributors',
            },
          },
          layers: [
            {
              id: 'osm-tiles',
              type: 'raster',
              source: 'osm',
              paint: {
                'raster-saturation': -0.88,
                'raster-contrast': 0.08,
              },
            },
          ],
        },
        center: initialCenter,
        zoom: 15,
        pitch: 0,
        attributionControl: { compact: mini },
        interactive: !mini,
      })
    } catch {
      setTileError(true)
      setFallbackMode(true)
      return
    }

    mapRef.current = map
    setMapMounted(true)
    map.on('error', () => setTileError(true))
    map.on('load', () => {
      if (!map) return
      map.addSource('rs-accuracy', {
        type: 'geojson',
        data: { type: 'FeatureCollection', features: [] },
      })
      map.addLayer({
        id: 'rs-accuracy-fill',
        type: 'fill',
        source: 'rs-accuracy',
        paint: { 'fill-color': '#181818', 'fill-opacity': 0.14 },
      })
      map.addLayer({
        id: 'rs-accuracy-line',
        type: 'line',
        source: 'rs-accuracy',
        paint: { 'line-color': '#181818', 'line-width': 1.2, 'line-dasharray': [2, 2] },
      })

      map.addSource('rs-route', {
        type: 'geojson',
        data: { type: 'FeatureCollection', features: [] },
      })
      map.addLayer({
        id: 'rs-route-line',
        type: 'line',
        source: 'rs-route',
        paint: { 'line-color': '#0b0b0b', 'line-width': 3.2, 'line-opacity': 0.88 },
      })

      // Clustered GeoJSON source for large observation sets
      map.addSource('rs-clusters', {
        type: 'geojson',
        data: { type: 'FeatureCollection', features: [] },
        cluster: true,
        clusterMaxZoom: 16,
        clusterRadius: 42,
      })
      map.addLayer({
        id: 'rs-cluster-circles',
        type: 'circle',
        source: 'rs-clusters',
        filter: ['has', 'point_count'],
        paint: {
          'circle-color': '#111111',
          'circle-radius': ['step', ['get', 'point_count'], 16, 10, 20, 30, 25],
          'circle-stroke-width': 2,
          'circle-stroke-color': '#fafaf8',
        },
      })
      setMapReady(true)
    })

    const ro = new ResizeObserver(() => map?.resize())
    ro.observe(containerRef.current)

    return () => {
      ro.disconnect()
      markersRef.current.forEach((m) => m.remove())
      markersRef.current = []
      userMarkerRef.current?.remove()
      userMarkerRef.current = null
      map?.remove()
      mapRef.current = null
      setMapMounted(false)
      setMapReady(false)
    }
    // Intentionally initialize once per consent/data availability transition
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [consent, hasData, mini])

  // Update GeoJSON sources dynamically
  useEffect(() => {
    const map = mapRef.current
    if (!map || !mapReady) return
    ;(map.getSource('rs-route') as maplibregl.GeoJSONSource | undefined)?.setData(routeGeoJson)
    ;(map.getSource('rs-accuracy') as maplibregl.GeoJSONSource | undefined)?.setData(accuracyGeoJson)
    ;(map.getSource('rs-clusters') as maplibregl.GeoJSONSource | undefined)?.setData(clusterGeoJson)
  }, [mapReady, routeGeoJson, accuracyGeoJson, clusterGeoJson])

  // Update pitch for optional 3D tilted view
  useEffect(() => {
    mapRef.current?.easeTo({ pitch: pitch3D ? 48 : 0, duration: 300 })
  }, [pitch3D])

  // Update live user location marker & optional follow camera
  useEffect(() => {
    const map = mapRef.current
    if (!map || !mapMounted) return
    if (userPoint) {
      if (!userMarkerRef.current) {
        const el = document.createElement('div')
        el.className = 'user-dot'
        el.setAttribute('aria-label', 'Current device location')
        userMarkerRef.current = new maplibregl.Marker({ element: el })
          .setLngLat([userPoint.lng, userPoint.lat])
          .addTo(map)
      } else {
        userMarkerRef.current.setLngLat([userPoint.lng, userPoint.lat])
      }
      if (follow) {
        map.easeTo({ center: [userPoint.lng, userPoint.lat], duration: 300 })
      }
    } else {
      userMarkerRef.current?.remove()
      userMarkerRef.current = null
    }
  }, [userPoint, follow, mapMounted])

  // Update clickable DOM hazard observation markers (.pin preserves existing accessible selector)
  useEffect(() => {
    const map = mapRef.current
    if (!map || !mapMounted) return
    markersRef.current.forEach((m) => m.remove())
    markersRef.current = []

    const bounds = new maplibregl.LngLatBounds()
    for (const p of pins) {
      bounds.extend([p.lng, p.lat])
      const el = document.createElement('button')
      el.type = 'button'
      const lvl = p.riskLevel ?? 'Unknown'
      el.className = `pin ${lvl}`
      el.textContent = lvl === 'Unknown' || lvl === 'Unassessed' ? '·' : lvl[0]
      el.title =
        `${p.label}` +
        (p.confidence != null ? ` · ${(p.confidence * 100).toFixed(1)}%` : '') +
        (p.approximate ? ' (approximate GPS)' : '')
      el.setAttribute('aria-label', el.title)
      el.addEventListener('click', () => onSelectPin?.(p.id))
      markersRef.current.push(new maplibregl.Marker({ element: el }).setLngLat([p.lng, p.lat]).addTo(map))
    }

    if (!userPoint && pins.length > 1) {
      map.fitBounds(bounds, { padding: 36, maxZoom: 16, duration: 0 })
    } else if (!userPoint && pins.length === 1) {
      map.setCenter([pins[0].lng, pins[0].lat])
    }
  }, [pins, userPoint, onSelectPin, mapMounted])

  if (!hasData) return <p className="empty" role="status">{emptyMessage}</p>

  if (!consent) {
    return (
      <div className="empty stack map-consent">
        <p>Loading map tiles shares the viewed area with OpenStreetMap (public tile server).</p>
        <button className="btn" onClick={() => setConsent(true)}>
          Load map
        </button>
      </div>
    )
  }

  return (
    <div className={'geo maplibre-wrap ' + (mini ? 'mini' : '')}>
      {fallbackMode ? (
        <div className="map-fallback-grid" role="region" aria-label="Hazard locations coordinate view">
          <div className="map-fallback-pins">
            {pins.map((p) => {
              const lvl = p.riskLevel ?? 'Unknown'
              return (
                <button
                  key={p.id}
                  type="button"
                  className={`pin ${lvl}`}
                  title={`${p.label}${p.confidence != null ? ` · ${(p.confidence * 100).toFixed(1)}%` : ''}`}
                  aria-label={p.label}
                  onClick={() => onSelectPin?.(p.id)}
                >
                  {lvl === 'Unknown' || lvl === 'Unassessed' ? '·' : lvl[0]}
                </button>
              )
            })}
          </div>
          {userPoint && (
            <small className="map-fallback-note">
              GPS {userPoint.lat.toFixed(5)}, {userPoint.lng.toFixed(5)}
            </small>
          )}
        </div>
      ) : (
        <div ref={containerRef} role="region" aria-label="Hazard locations map" />
      )}
      {!mini && (
        <div className="map-controls" role="group" aria-label="Map controls">
          <button
            type="button"
            className="map-ctrl"
            aria-label="Zoom in"
            onClick={() => mapRef.current?.zoomIn()}
          >
            <Plus />
          </button>
          <button
            type="button"
            className="map-ctrl"
            aria-label="Zoom out"
            onClick={() => mapRef.current?.zoomOut()}
          >
            <Minus />
          </button>
          <button
            type="button"
            className={follow ? 'map-ctrl active' : 'map-ctrl'}
            aria-label="Follow user location"
            aria-pressed={follow}
            onClick={() => setFollow((f) => !f)}
          >
            <LocateFixed />
          </button>
          <button
            type="button"
            className={pitch3D ? 'map-ctrl active' : 'map-ctrl'}
            aria-label="Toggle 3D tilt view"
            aria-pressed={pitch3D}
            onClick={() => setPitch3D((v) => !v)}
          >
            <Layers />
          </button>
          <button
            type="button"
            className="map-ctrl"
            aria-label="Reset map bearing"
            onClick={() => mapRef.current?.resetNorth()}
          >
            <Compass />
          </button>
        </div>
      )}
      {tileError && (
        <span className="map-error" role="status">
          Map tiles unavailable
        </span>
      )}
    </div>
  )
}

export function observationsToPins(observations: LiveHazardObservation[]): MapPin[] {
  return observations.flatMap((o) =>
    o.gps && o.gps.verified
      ? [
          {
            id: o.id,
            lat: o.gps.lat,
            lng: o.gps.lng,
            label: `${o.className} · ${o.locationStatus === 'approximate' ? 'approx GPS' : 'GPS'}`,
            confidence: o.maxConfidence,
            accuracyMeters: o.locationUncertaintyMeters,
            timestamp: o.firstSeenAt,
            approximate: o.locationStatus === 'approximate',
            riskLevel: 'Unassessed',
          },
        ]
      : [],
  )
}
