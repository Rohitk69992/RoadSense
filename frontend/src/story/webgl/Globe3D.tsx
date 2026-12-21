import { useEffect, useMemo, useRef, useState } from 'react'
import { Canvas, useFrame } from '@react-three/fiber'
import * as THREE from 'three'
import { land } from '../land'
import { WebGLBoundary, canUseWebGL } from './WebGLBoundary'

const RAD = Math.PI / 180

function buildLandPoints(radius = 2.02): THREE.BufferGeometry {
  const coords: number[] = []
  for (let y = 0; y < land.length; y += 2) {
    const lat = (y - 89) * RAD
    const c = Math.cos(lat)
    const s = Math.sin(lat)
    if (c < 0.05) continue
    for (let x = 0; x < land[y].length; x += 2) {
      for (let lon = land[y][x]; lon < land[y][x + 1]; lon += 2.1 / c) {
        const phi = lon * RAD
        coords.push(radius * c * Math.sin(phi), radius * s, radius * c * Math.cos(phi))
      }
    }
  }
  const geo = new THREE.BufferGeometry()
  geo.setAttribute('position', new THREE.Float32BufferAttribute(coords, 3))
  return geo
}

function GlobeInner() {
  const groupRef = useRef<THREE.Group>(null)
  const pointsGeo = useMemo(() => buildLandPoints(2.02), [])
  const sphereGeo = useMemo(() => new THREE.SphereGeometry(1.98, 42, 42), [])

  useEffect(() => {
    return () => {
      pointsGeo.dispose()
      sphereGeo.dispose()
    }
  }, [pointsGeo, sphereGeo])

  useFrame((_, delta) => {
    if (groupRef.current) {
      groupRef.current.rotation.y += Math.min(delta, 0.05) * 0.14
    }
  })

  return (
    <group ref={groupRef} rotation={[0.18, -0.65, -0.14]}>
      <mesh geometry={sphereGeo}>
        <meshStandardMaterial color="#0e0e0e" roughness={0.95} metalness={0.05} />
      </mesh>
      <mesh geometry={sphereGeo} scale={1.003}>
        <meshBasicMaterial color="#383836" wireframe transparent opacity={0.28} />
      </mesh>
      <points geometry={pointsGeo}>
        <pointsMaterial color="#e4e4de" size={0.036} sizeAttenuation transparent opacity={0.9} />
      </points>
    </group>
  )
}

export default function Globe3D({ still }: { still: boolean }) {
  const [supported] = useState(() => !still && canUseWebGL())
  const [lost, setLost] = useState(false)
  const wrapRef = useRef<HTMLDivElement>(null)
  const [visible, setVisible] = useState(false)
  const [ready, setReady] = useState(false)

  useEffect(() => {
    const el = wrapRef.current
    if (!el) return
    const io = new IntersectionObserver(([e]) => setVisible(e.isIntersecting), { threshold: 0.05 })
    io.observe(el)
    return () => io.disconnect()
  }, [])

  const fallback = (
    <svg viewBox="0 0 320 320" className="globe-fallback" aria-hidden="true">
      <circle cx="160" cy="160" r="144" fill="none" stroke="currentColor" strokeOpacity="0.4" />
      <ellipse cx="160" cy="160" rx="88" ry="144" fill="none" stroke="currentColor" strokeOpacity="0.3" />
      <ellipse cx="160" cy="160" rx="34" ry="144" fill="none" stroke="currentColor" strokeOpacity="0.25" />
      <line x1="16" y1="160" x2="304" y2="160" stroke="currentColor" strokeOpacity="0.3" />
      <line x1="36" y1="100" x2="284" y2="100" stroke="currentColor" strokeOpacity="0.22" />
      <line x1="36" y1="220" x2="284" y2="220" stroke="currentColor" strokeOpacity="0.22" />
    </svg>
  )

  if (!supported || lost) return fallback

  return (
    <div ref={wrapRef} className="globe-3d">
      <WebGLBoundary fallback={fallback}>
        <Canvas
          data-ready={ready ? 'true' : undefined}
          dpr={[1, 1.5]}
          camera={{ fov: 36, position: [0, 0, 6.2] }}
          gl={{ antialias: true, alpha: true, powerPreference: 'low-power' }}
          frameloop={visible ? 'always' : 'demand'}
          onCreated={({ gl }) => {
            gl.domElement.dataset.ready = 'true'
            setReady(true)
            gl.domElement.addEventListener('webglcontextlost', (e) => {
              e.preventDefault()
              setLost(true)
            })
          }}
        >
          <ambientLight intensity={0.8} />
          <directionalLight position={[5, 4, 5]} intensity={1.1} />
          <GlobeInner />
        </Canvas>
      </WebGLBoundary>
    </div>
  )
}
