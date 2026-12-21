import { useEffect, useMemo, useRef, useState } from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import * as THREE from 'three'
import { clamp, type Quality } from '../../app/motion'
import { WebGLBoundary, canUseWebGL } from './WebGLBoundary'

function pseudoNoise(x: number, z: number): number {
  const s = Math.sin(x * 0.14 + z * 0.08) * Math.cos(x * 0.07 - z * 0.12)
  const d = Math.sin(x * 0.37 - z * 0.29) * 0.35
  const r = Math.cos(x * 0.8 + z * 0.65) * 0.12
  return s + d + r
}

function buildRoadCurveX(z: number): number {
  return Math.sin(z * 0.055) * 3.8 + Math.sin(z * 0.022 + 0.8) * 5.2
}

function makeAsphaltTexture(): THREE.CanvasTexture {
  const c = document.createElement('canvas')
  c.width = 512
  c.height = 512
  const ctx = c.getContext('2d')!
  ctx.fillStyle = '#181818'
  ctx.fillRect(0, 0, 512, 512)
  // Subtle deterministic micro-aggregate texture (no external URLs)
  for (let i = 0; i < 9000; i++) {
    const x = (i * 73.137) % 512
    const y = (i * 197.419) % 512
    const v = 18 + Math.floor(((Math.sin(i * 12.9898) * 43758.5453) % 1 + 1) * 14)
    ctx.fillStyle = `rgb(${v},${v},${v})`
    ctx.fillRect(x, y, 2, 2)
  }
  // Lane edges
  ctx.fillStyle = '#f2f2ee'
  ctx.fillRect(14, 0, 8, 512)
  ctx.fillRect(490, 0, 8, 512)
  // Subtle inner wear bands
  ctx.fillStyle = 'rgba(255,255,255,0.035)'
  ctx.fillRect(92, 0, 96, 512)
  ctx.fillRect(324, 0, 96, 512)
  // Dashed center line
  ctx.fillStyle = '#d9d9d4'
  for (let y = 16; y < 512; y += 128) {
    ctx.fillRect(252, y, 8, 64)
  }
  const tex = new THREE.CanvasTexture(c)
  tex.wrapS = THREE.ClampToEdgeWrapping
  tex.wrapT = THREE.RepeatWrapping
  tex.repeat.set(1, 14)
  tex.colorSpace = THREE.SRGBColorSpace
  tex.needsUpdate = true
  return tex
}

function buildTerrainGeometry(segsX: number, segsZ: number): THREE.BufferGeometry {
  const geo = new THREE.PlaneGeometry(76, 120, segsX, segsZ)
  geo.rotateX(-Math.PI / 2)
  const pos = geo.attributes.position
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i)
    const z = pos.getZ(i)
    const center = buildRoadCurveX(z)
    const dist = Math.abs(x - center)
    const corridor = clamp((dist - 5.2) / 14.0)
    const ridge = Math.pow(corridor, 1.35) * (3.2 + Math.max(0, dist - 8) * 0.14)
    const n = pseudoNoise(x, z)
    const y = corridor * (n * 2.1 + ridge) - 0.12
    pos.setY(i, y)
  }
  geo.computeVertexNormals()
  return geo
}

function buildRoadRibbonGeometry(segsZ: number): THREE.BufferGeometry {
  const halfW = 4.6
  const positions: number[] = []
  const uvs: number[] = []
  const indices: number[] = []
  for (let j = 0; j <= segsZ; j++) {
    const f = j / segsZ
    const z = -60 + f * 120
    const cx = buildRoadCurveX(z)
    positions.push(cx - halfW, 0.02, z, cx + halfW, 0.02, z)
    uvs.push(0, f, 1, f)
    if (j < segsZ) {
      const a = j * 2
      indices.push(a, a + 2, a + 1, a + 1, a + 2, a + 3)
    }
  }
  const geo = new THREE.BufferGeometry()
  geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3))
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2))
  geo.setIndex(indices)
  geo.computeVertexNormals()
  return geo
}

function buildParticleMorphGeometry(count: number): THREE.BufferGeometry {
  const posRoad = new Float32Array(count * 3)
  const posPothole = new Float32Array(count * 3)
  const posWordmarkRing = new Float32Array(count * 3)
  const seeds = new Float32Array(count)

  for (let i = 0; i < count; i++) {
    const u = ((i * 2654435761) % 100000) / 100000
    const v = ((i * 1597334677) % 100000) / 100000
    const w = ((i * 3812015801) % 100000) / 100000
    seeds[i] = w

    // Target 0: 3D road corridor & surrounding elevation scan
    const z = -52 + v * 100
    const cx = buildRoadCurveX(z)
    const xOffset = (u - 0.5) * 44
    const x0 = cx + xOffset
    const dist = Math.abs(xOffset)
    const corr = clamp((dist - 4.8) / 14.0)
    const y0 = corr * (pseudoNoise(x0, z) * 2.1 + Math.pow(corr, 1.35) * 4.5) + 0.08
    posRoad[i * 3] = x0
    posRoad[i * 3 + 1] = y0
    posRoad[i * 3 + 2] = z

    // Target 1: Illustrative pothole surface cavity scan (decorative)
    const rad = Math.sqrt(u) * 14
    const ang = v * Math.PI * 2
    const px = Math.cos(ang) * rad + 5
    const pz = Math.sin(ang) * rad - 8
    const crater = -3.4 * Math.exp(-(rad * rad) / 26.0)
    const rim = 0.65 * Math.exp(-Math.pow((rad - 6.2) / 1.8, 2))
    const rough = Math.sin(px * 1.1) * Math.cos(pz * 1.3) * 0.25
    posPothole[i * 3] = px
    posPothole[i * 3 + 1] = 2.8 + crater + rim + rough
    posPothole[i * 3 + 2] = pz

    // Target 2: Concentric technical radar/detection grid structure
    const ringIdx = Math.floor(u * 12)
    const r2 = 2.2 + ringIdx * 1.45
    const a2 = v * Math.PI * 2
    posWordmarkRing[i * 3] = Math.cos(a2) * r2 + 6
    posWordmarkRing[i * 3 + 1] = 3.1 + Math.sin(r2 * 0.7 - a2 * 2) * 0.45
    posWordmarkRing[i * 3 + 2] = Math.sin(a2) * r2 - 12
  }

  const geo = new THREE.BufferGeometry()
  geo.setAttribute('position', new THREE.BufferAttribute(posRoad, 3))
  geo.setAttribute('aTargetA', new THREE.BufferAttribute(posPothole, 3))
  geo.setAttribute('aTargetB', new THREE.BufferAttribute(posWordmarkRing, 3))
  geo.setAttribute('aSeed', new THREE.BufferAttribute(seeds, 1))
  return geo
}

const particleVertex = /* glsl */ `
  uniform float uTime;
  uniform float uMorph;
  uniform float uIntro;
  uniform float uPixelRatio;
  attribute vec3 aTargetA;
  attribute vec3 aTargetB;
  attribute float aSeed;
  varying float vAlpha;

  void main() {
    float t1 = smoothstep(0.0, 1.0, clamp(uMorph, 0.0, 1.0));
    float t2 = smoothstep(0.0, 1.0, clamp(uMorph - 1.0, 0.0, 1.0));
    vec3 mixed = mix(position, aTargetA, t1);
    mixed = mix(mixed, aTargetB, t2);
    // Subtle organic wave displacement
    mixed.y += sin(mixed.x * 0.35 + uTime * 0.7 + aSeed * 6.2831) * 0.09;
    // Intro assembly scatter
    float scatter = (1.0 - uIntro) * 14.0;
    mixed.y += (aSeed - 0.5) * scatter;
    mixed.x += sin(aSeed * 43.1) * scatter * 0.6;

    vec4 mvPos = modelViewMatrix * vec4(mixed, 1.0);
    gl_Position = projectionMatrix * mvPos;
    float distAtten = clamp(180.0 / max(8.0, -mvPos.z), 1.0, 6.5);
    gl_PointSize = (1.15 + aSeed * 1.45) * distAtten * 0.52 * uPixelRatio;
    float depthFade = smoothstep(90.0, 16.0, -mvPos.z);
    vAlpha = (0.28 + 0.58 * aSeed) * depthFade * uIntro;
  }
`

const particleFragment = /* glsl */ `
  varying float vAlpha;
  void main() {
    vec2 c = gl_PointCoord - vec2(0.5);
    float d = dot(c, c);
    if (d > 0.25) discard;
    float soft = smoothstep(0.25, 0.02, d);
    gl_FragColor = vec4(0.95, 0.95, 0.93, vAlpha * soft);
  }
`

function RoadSceneInner({
  mode,
  quality,
  onReady,
}: {
  mode: number
  quality: Quality
  onReady: () => void
}) {
  const { camera } = useThree()
  const terrainMatRef = useRef<THREE.MeshStandardMaterial>(null)
  const wireMatRef = useRef<THREE.MeshBasicMaterial>(null)
  const roadMatRef = useRef<THREE.MeshStandardMaterial>(null)
  const pointer = useRef({ x: 0, y: 0, sx: 0, sy: 0 })
  const morphVal = useRef(mode)
  const introVal = useRef(quality === 'reduced' ? 1 : 0)
  const scrollVal = useRef(0)

  const segs = quality === 'high' ? { x: 90, z: 120, pts: 15000 } : { x: 64, z: 86, pts: 9000 }
  const terrainGeo = useMemo(() => buildTerrainGeometry(segs.x, segs.z), [segs.x, segs.z])
  const roadGeo = useMemo(() => buildRoadRibbonGeometry(segs.z), [segs.z])
  const roadTex = useMemo(() => makeAsphaltTexture(), [])
  const particleGeo = useMemo(() => buildParticleMorphGeometry(segs.pts), [segs.pts])

  const particleUniforms = useMemo(
    () => ({
      uTime: { value: 0 },
      uMorph: { value: mode },
      uIntro: { value: quality === 'reduced' ? 1 : 0 },
      uPixelRatio: { value: Math.min(window.devicePixelRatio || 1, 1.75) },
    }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [],
  )

  useEffect(() => {
    onReady()
    const onMove = (e: PointerEvent) => {
      if (e.pointerType !== 'mouse') return
      pointer.current.x = e.clientX / window.innerWidth - 0.5
      pointer.current.y = e.clientY / window.innerHeight - 0.5
    }
    const onScroll = () => {
      scrollVal.current = clamp(window.scrollY / Math.max(1, window.innerHeight))
    }
    window.addEventListener('pointermove', onMove, { passive: true })
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => {
      window.removeEventListener('pointermove', onMove)
      window.removeEventListener('scroll', onScroll)
    }
  }, [onReady])

  useEffect(() => {
    return () => {
      terrainGeo.dispose()
      roadGeo.dispose()
      roadTex.dispose()
      particleGeo.dispose()
    }
  }, [terrainGeo, roadGeo, roadTex, particleGeo])

  useFrame((state, delta) => {
    const dt = Math.min(delta, 0.05)
    const t = state.clock.elapsedTime
    introVal.current = Math.min(1, introVal.current + dt * 0.95)
    const easedIntro = 1 - Math.pow(1 - introVal.current, 3)
    morphVal.current += (mode - morphVal.current) * Math.min(1, dt * 3.8)
    pointer.current.sx += (pointer.current.x - pointer.current.sx) * Math.min(1, dt * 4)
    pointer.current.sy += (pointer.current.y - pointer.current.sy) * Math.min(1, dt * 4)

    // Scroll road texture subtly forward when not in particle mode
    roadTex.offset.y -= dt * 0.24 * (1 - clamp(morphVal.current - 1))

    particleUniforms.uTime.value = t
    particleUniforms.uMorph.value = morphVal.current
    particleUniforms.uIntro.value = easedIntro

    const solidWeight = 1 - clamp(morphVal.current * 0.85)
    const wireWeight = 0.08 + clamp(1 - Math.abs(morphVal.current - 1)) * 0.42
    if (terrainMatRef.current) {
      terrainMatRef.current.opacity = Math.max(0.08, solidWeight * 0.94)
    }
    if (wireMatRef.current) {
      wireMatRef.current.opacity = wireWeight
    }
    if (roadMatRef.current) {
      roadMatRef.current.opacity = Math.max(0.14, 1 - clamp(morphVal.current - 0.5) * 0.86)
    }

    // Controlled perspective camera drift + pointer parallax + scroll reveal
    const targetX = -4.2 + pointer.current.sx * 2.8 + scrollVal.current * 2.4
    const targetY = 5.4 - pointer.current.sy * 1.4 + scrollVal.current * 2.6 + clamp(morphVal.current - 1) * 3.5
    const targetZ = 22.5 - scrollVal.current * 6.5
    camera.position.set(targetX, targetY, targetZ)
    camera.lookAt(5.2 + pointer.current.sx * 1.4, 0.4 + clamp(morphVal.current - 1) * 2.0, -14)
  })

  return (
    <>
      <color attach="background" args={['#060606']} />
      <fog attach="fog" args={['#060606', 18, 76]} />
      <ambientLight intensity={0.45} />
      <directionalLight position={[12, 18, 10]} intensity={1.35} color="#f5f5f2" />
      <directionalLight position={[-14, 8, -20]} intensity={0.7} color="#bcbcb6" />

      <mesh geometry={terrainGeo} position={[0, 0, 0]}>
        <meshStandardMaterial
          ref={terrainMatRef}
          color="#171717"
          roughness={0.86}
          metalness={0.14}
          transparent
          opacity={0.94}
        />
      </mesh>
      <mesh geometry={terrainGeo} position={[0, 0.03, 0]}>
        <meshBasicMaterial
          ref={wireMatRef}
          color="#bdbdb7"
          wireframe
          transparent
          opacity={0.12}
          depthWrite={false}
        />
      </mesh>
      <mesh geometry={roadGeo}>
        <meshStandardMaterial
          ref={roadMatRef}
          map={roadTex}
          roughness={0.62}
          metalness={0.22}
          transparent
          opacity={1}
        />
      </mesh>
      <points geometry={particleGeo}>
        <shaderMaterial
          vertexShader={particleVertex}
          fragmentShader={particleFragment}
          uniforms={particleUniforms}
          transparent
          depthWrite={false}
          blending={THREE.AdditiveBlending}
        />
      </points>
    </>
  )
}

export default function RoadEnvironment3D({
  mode,
  quality,
  fallback,
}: {
  mode: number
  quality: Quality
  fallback: React.ReactNode
}) {
  const wrapRef = useRef<HTMLDivElement>(null)
  const [visible, setVisible] = useState(true)
  const [contextLost, setContextLost] = useState(false)
  const [supported] = useState(() => (quality === 'reduced' ? false : canUseWebGL()))
  const [ready, setReady] = useState(false)

  useEffect(() => {
    const el = wrapRef.current
    if (!el) return
    const io = new IntersectionObserver(
      ([entry]) => setVisible(entry.isIntersecting && !document.hidden),
      { threshold: 0.01 },
    )
    const onVis = () => setVisible(!document.hidden)
    io.observe(el)
    document.addEventListener('visibilitychange', onVis)
    return () => {
      io.disconnect()
      document.removeEventListener('visibilitychange', onVis)
    }
  }, [])

  if (!supported || contextLost || quality === 'reduced') {
    return <div className="fallback">{fallback}</div>
  }

  return (
    <div ref={wrapRef} className="surface-3d" data-ready={ready ? 'true' : undefined}>
      <WebGLBoundary fallback={<div className="fallback">{fallback}</div>}>
        <Canvas
          className="surface"
          data-ready={ready ? 'true' : undefined}
          dpr={quality === 'high' ? [1, 1.6] : [1, 1.25]}
          camera={{ fov: 44, near: 0.5, far: 140, position: [-4.2, 5.4, 22.5] }}
          gl={{ antialias: true, alpha: false, powerPreference: 'low-power' }}
          frameloop={visible ? 'always' : 'demand'}
          onCreated={({ gl }) => {
            const c = gl.domElement
            c.dataset.ready = 'true'
            c.addEventListener('webglcontextlost', (e) => {
              e.preventDefault()
              setContextLost(true)
            })
            c.addEventListener('webglcontextrestored', () => setContextLost(false))
          }}
        >
          <RoadSceneInner mode={mode} quality={quality} onReady={() => setReady(true)} />
        </Canvas>
      </WebGLBoundary>
    </div>
  )
}
