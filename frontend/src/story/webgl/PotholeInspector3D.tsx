import { useEffect, useMemo, useRef, useState } from 'react'
import { Canvas, useFrame } from '@react-three/fiber'
import { OrbitControls } from '@react-three/drei'
import * as THREE from 'three'
import { WebGLBoundary, canUseWebGL } from './WebGLBoundary'

export type InspectorMode = 'surface' | 'wireframe' | 'pointcloud' | 'bounds'

function buildCavityGeometry(segs = 88): THREE.BufferGeometry {
  const geo = new THREE.PlaneGeometry(8.5, 8.5, segs, segs)
  geo.rotateX(-Math.PI / 2)
  const pos = geo.attributes.position
  const colors = new Float32Array(pos.count * 3)
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i)
    const z = pos.getZ(i)
    // Asymmetric illustrative cavity (explicitly explanatory — NOT measured physical depth)
    const dx = x * 0.9 + z * 0.22
    const dz = z * 1.15 - x * 0.18
    const r2 = dx * dx + dz * dz
    const crater = -1.25 * Math.exp(-r2 / 3.4)
    const subCrater = -0.45 * Math.exp(-((x - 1.1) ** 2 + (z + 0.5) ** 2) / 1.1)
    const rim = 0.18 * Math.exp(-Math.pow(Math.sqrt(r2) - 2.15, 2) / 0.35)
    const asphalt = Math.sin(x * 7.2) * Math.cos(z * 6.8) * 0.025 + Math.sin(x * 16 + z * 13) * 0.012
    const y = crater + subCrater + rim + asphalt
    pos.setY(i, y)
    // Monochromatic height shading
    const shade = Math.max(0.12, Math.min(0.95, 0.72 + y * 0.45))
    colors[i * 3] = shade
    colors[i * 3 + 1] = shade
    colors[i * 3 + 2] = shade
  }
  geo.setAttribute('color', new THREE.BufferAttribute(colors, 3))
  geo.computeVertexNormals()
  return geo
}

function CavityMesh({ mode }: { mode: InspectorMode }) {
  const groupRef = useRef<THREE.Group>(null)
  const geo = useMemo(() => buildCavityGeometry(80), [])

  useEffect(() => {
    return () => {
      geo.dispose()
    }
  }, [geo])

  useFrame((state, delta) => {
    if (groupRef.current) {
      groupRef.current.rotation.y += Math.min(delta, 0.05) * 0.12
      groupRef.current.position.y = Math.sin(state.clock.elapsedTime * 0.7) * 0.06
    }
  })

  return (
    <group ref={groupRef}>
      {(mode === 'surface' || mode === 'bounds') && (
        <mesh geometry={geo}>
          <meshStandardMaterial vertexColors roughness={0.78} metalness={0.18} />
        </mesh>
      )}
      {(mode === 'wireframe' || mode === 'surface') && (
        <mesh geometry={geo} position={[0, 0.015, 0]}>
          <meshBasicMaterial
            color="#e8e8e4"
            wireframe
            transparent
            opacity={mode === 'wireframe' ? 0.85 : 0.16}
          />
        </mesh>
      )}
      {mode === 'pointcloud' && (
        <points geometry={geo}>
          <pointsMaterial size={0.07} vertexColors sizeAttenuation />
        </points>
      )}
      {mode === 'bounds' && (
        <group position={[0.25, -0.35, -0.05]}>
          <lineSegments>
            <edgesGeometry args={[new THREE.BoxGeometry(4.3, 1.55, 3.6)]} />
            <lineBasicMaterial color="#ffffff" />
          </lineSegments>
          <mesh position={[0, 0.775, 0]} rotation={[-Math.PI / 2, 0, 0]}>
            <ringGeometry args={[0.08, 0.11, 24]} />
            <meshBasicMaterial color="#ffffff" side={THREE.DoubleSide} />
          </mesh>
        </group>
      )}
    </group>
  )
}

export default function PotholeInspector3D({
  mode,
  still,
}: {
  mode: InspectorMode
  still: boolean
}) {
  const [supported] = useState(() => !still && canUseWebGL())
  const [lost, setLost] = useState(false)

  const fallback = (
    <svg viewBox="0 0 480 340" className="inspector-fallback" aria-hidden="true">
      {Array.from({ length: 18 }, (_, i) => (
        <ellipse
          key={i}
          cx="240"
          cy="170"
          rx={22 + i * 11}
          ry={10 + i * 6.4}
          fill="none"
          stroke="currentColor"
          strokeOpacity={0.2 + (i / 18) * 0.6}
          strokeWidth={i === 10 && mode === 'bounds' ? 2 : 0.9}
        />
      ))}
      {mode === 'bounds' && (
        <rect
          x="105"
          y="78"
          width="270"
          height="184"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.5"
          strokeDasharray="6 4"
        />
      )}
    </svg>
  )

  if (!supported || lost) return <div className="inspector-stage">{fallback}</div>

  return (
    <div className="inspector-stage">
      <WebGLBoundary fallback={fallback}>
        <Canvas
          dpr={[1, 1.5]}
          camera={{ fov: 40, position: [5.4, 4.4, 6.2] }}
          gl={{ antialias: true, powerPreference: 'low-power' }}
          onCreated={({ gl }) => {
            gl.domElement.addEventListener('webglcontextlost', (e) => {
              e.preventDefault()
              setLost(true)
            })
          }}
        >
          <color attach="background" args={['#0d0d0d']} />
          <ambientLight intensity={0.45} />
          <directionalLight position={[6, 10, 5]} intensity={1.4} color="#fafaf8" />
          <directionalLight position={[-6, 4, -5]} intensity={0.55} color="#999994" />
          <CavityMesh mode={mode} />
          <OrbitControls
            enablePan={false}
            enableZoom={false}
            enableDamping
            minPolarAngle={0.45}
            maxPolarAngle={1.35}
          />
        </Canvas>
      </WebGLBoundary>
    </div>
  )
}
