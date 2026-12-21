import { useEffect, useMemo, useRef, useState } from 'react'
import { Canvas, useFrame } from '@react-three/fiber'
import * as THREE from 'three'
import { WebGLBoundary, canUseWebGL } from './WebGLBoundary'

function PipelineInner({ stageRef }: { stageRef: React.MutableRefObject<number> }) {
  const root = useRef<THREE.Group>(null)
  const framePlane = useRef<THREE.Mesh>(null)
  const detectBox = useRef<THREE.LineSegments>(null)
  const trackLine = useRef<THREE.Line>(null)
  const geoGrid = useRef<THREE.GridHelper>(null)
  const markerRing = useRef<THREE.Mesh>(null)

  const boxEdges = useMemo(
    () => new THREE.EdgesGeometry(new THREE.BoxGeometry(2.1, 1.35, 0.25)),
    [],
  )
  const trackGeo = useMemo(() => {
    const pts = [
      new THREE.Vector3(-2.4, -0.2, 0.9),
      new THREE.Vector3(-1.3, 0.05, 0.3),
      new THREE.Vector3(-0.15, 0.12, -0.2),
      new THREE.Vector3(1.1, 0.25, -0.7),
      new THREE.Vector3(2.2, 0.35, -1.1),
    ]
    return new THREE.BufferGeometry().setFromPoints(pts)
  }, [])
  const trackMat = useMemo(() => new THREE.LineBasicMaterial({ color: '#f2f2ee' }), [])
  const trackObj = useMemo(() => new THREE.Line(trackGeo, trackMat), [trackGeo, trackMat])

  useEffect(() => {
    return () => {
      boxEdges.dispose()
      trackGeo.dispose()
      trackMat.dispose()
    }
  }, [boxEdges, trackGeo, trackMat])

  useFrame((state, delta) => {
    const s = Math.max(0, Math.min(6, stageRef.current))
    const t = state.clock.elapsedTime
    if (root.current) {
      root.current.rotation.y = THREE.MathUtils.lerp(
        root.current.rotation.y,
        (s / 6) * 0.95 - 0.35 + Math.sin(t * 0.4) * 0.04,
        Math.min(1, delta * 4),
      )
      root.current.rotation.x = THREE.MathUtils.lerp(
        root.current.rotation.x,
        s >= 4 ? 0.55 : 0.18,
        Math.min(1, delta * 4),
      )
    }
    if (framePlane.current) {
      const targetScale = s >= 1 ? 1.0 : 0.72 + Math.sin(t * 1.2) * 0.02
      framePlane.current.scale.setScalar(
        THREE.MathUtils.lerp(framePlane.current.scale.x, targetScale, Math.min(1, delta * 4)),
      )
    }
    if (detectBox.current) {
      detectBox.current.visible = s >= 1.5
      detectBox.current.position.x = s >= 3 ? Math.sin(t * 0.9) * 0.25 : 0
    }
    if (trackLine.current) {
      trackLine.current.visible = s >= 2.6
    }
    if (geoGrid.current) {
      geoGrid.current.visible = s >= 3.6
    }
    if (markerRing.current) {
      markerRing.current.visible = s >= 4.6
      const pulse = 1 + Math.sin(t * 2.4) * 0.15
      markerRing.current.scale.set(pulse, pulse, 1)
    }
  })

  return (
    <group ref={root}>
      <mesh ref={framePlane} position={[0, 0, -0.4]}>
        <planeGeometry args={[4.4, 2.6, 8, 6]} />
        <meshBasicMaterial color="#969690" wireframe transparent opacity={0.42} />
      </mesh>
      <lineSegments ref={detectBox} geometry={boxEdges} position={[0, -0.1, 0.05]}>
        <lineBasicMaterial color="#fafaf8" />
      </lineSegments>
      <primitive ref={trackLine} object={trackObj} />
      <gridHelper ref={geoGrid} args={[6.4, 12, '#666662', '#313130']} position={[0, -1.25, 0]} />
      <mesh ref={markerRing} position={[0, -1.22, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[0.35, 0.48, 32]} />
        <meshBasicMaterial color="#fafaf8" side={THREE.DoubleSide} />
      </mesh>
    </group>
  )
}

export default function PipelineStory3D({
  stageRef,
  still,
}: {
  stageRef: React.MutableRefObject<number>
  still: boolean
}) {
  const [supported] = useState(() => !still && canUseWebGL())
  const [lost, setLost] = useState(false)

  const fallback = (
    <svg viewBox="0 0 420 260" className="pipeline-fallback" aria-hidden="true">
      <rect x="40" y="34" width="340" height="192" fill="none" stroke="currentColor" strokeOpacity="0.4" />
      <rect x="135" y="78" width="150" height="96" fill="none" stroke="currentColor" strokeWidth="1.5" />
      <path d="M90 190 Q180 120 330 84" fill="none" stroke="currentColor" strokeDasharray="5 4" />
      <circle cx="210" cy="126" r="6" fill="currentColor" />
    </svg>
  )

  if (!supported || lost) return <div className="pipeline-3d">{fallback}</div>

  return (
    <div className="pipeline-3d">
      <WebGLBoundary fallback={fallback}>
        <Canvas
          dpr={[1, 1.4]}
          camera={{ fov: 38, position: [0, 0.8, 7.2] }}
          gl={{ antialias: true, alpha: true, powerPreference: 'low-power' }}
          onCreated={({ gl }) => {
            gl.domElement.addEventListener('webglcontextlost', (e) => {
              e.preventDefault()
              setLost(true)
            })
          }}
        >
          <PipelineInner stageRef={stageRef} />
        </Canvas>
      </WebGLBoundary>
    </div>
  )
}
