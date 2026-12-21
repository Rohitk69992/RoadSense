import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import gsap from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import {
  ArrowUpRight,
  ArrowLeft,
  ArrowRight,
  ArrowDown,
  ArrowUp,
  Menu,
  X,
  Camera,
  FileVideo,
  MapPin,
} from 'lucide-react'
import { Brand } from '../shared/Brand'
import { VideoEntry, ServiceStatus } from '../shared/Overview'
import { useStory } from './useStory'
import type { Quality } from '../app/motion'
import type { InspectorMode } from './webgl/PotholeInspector3D'
import './story.css'

gsap.registerPlugin(ScrollTrigger)

const RoadEnvironment3D = lazy(() => import('./webgl/RoadEnvironment3D'))
const PotholeInspector3D = lazy(() => import('./webgl/PotholeInspector3D'))
const PipelineStory3D = lazy(() => import('./webgl/PipelineStory3D'))
const Globe3D = lazy(() => import('./webgl/Globe3D'))

const studies = ['Terrain', 'Wireframe', 'Point cloud'] as const
const inspectorModes: { id: InspectorMode; label: string }[] = [
  { id: 'surface', label: 'Surface' },
  { id: 'wireframe', label: 'Wireframe' },
  { id: 'pointcloud', label: 'Point cloud' },
  { id: 'bounds', label: 'Detection bounds' },
]

const pipelineStages = [
  {
    code: '01',
    title: 'Camera acquisition',
    status: 'Implemented',
    body: 'User-approved browser camera capture via MediaDevices or local MP4/WebM recording. No silent activation.',
  },
  {
    code: '02',
    title: 'Frame processing',
    status: 'Implemented',
    body: 'Bounded single-slot frame queue over WebSocket with stale-frame dropping, timestamps, and aspect-safe normalization.',
  },
  {
    code: '03',
    title: 'Object detection',
    status: 'Implemented',
    body: 'Model-agnostic FastAPI inference returning genuine normalized bounding boxes and confidence scores from verified weights.',
  },
  {
    code: '04',
    title: 'Object tracking',
    status: 'Implemented',
    body: 'Isolated per-session Kalman + IoU ByteTrack assignment preserving identities across consecutive frames.',
  },
  {
    code: '05',
    title: 'Geographical association',
    status: 'Approximate',
    body: 'Device GPS watchPosition paired with detection timestamps. Observations carry explicit accuracy uncertainty — never claimed exact.',
  },
  {
    code: '06',
    title: 'Hazard event generation',
    status: 'Implemented',
    body: 'Temporal confirmation, track deduplication, and Haversine spatial merging. Physical severity remains unassessed until calibrated.',
  },
  {
    code: '07',
    title: 'Mapping & history',
    status: 'Implemented',
    body: 'Interactive MapLibre GL JS layers and persistent session records surviving restarts. No fabricated markers or routes.',
  },
]

function PrintPlate({ index }: { index: number }) {
  return (
    <div className={'plate p' + (index % 3)} aria-hidden="true">
      <svg viewBox="0 0 520 420" fill="none" stroke="currentColor">
        {Array.from({ length: 44 }, (_, i) => {
          const j = i - 22
          const d = [
            `M${48 + i * 9} 460 C${600 - i * 3} 210 ${20 + i * 7} 180 ${256 + j * 2} -20`,
            `M-10 ${410 - i * 7} Q100 ${400 - i * 9} 260 ${290 - i * 4 + 54 * Math.sin(i * 0.14)} T540 ${335 - i * 6}`,
            `M260 ${196 - i * 4} C${278 + i * 6} ${150 - i * 5} ${350 + i * 4} ${250 + i * 3} 260 ${252 + i * 4} C${185 - i * 7} ${300 + i * 4} ${164 - i * 3} ${196 - i * 2} 260 ${196 - i * 4}`,
          ][index % 3]
          return <path key={i} d={d} strokeWidth={i % 6 === 0 ? 1.4 : 0.65} />
        })}
      </svg>
      <div className="wipe">
        {Array.from({ length: 48 }, (_, i) => (
          <i key={i} style={{ '--phase': ((i * 7) % 17) / 18 } as React.CSSProperties} />
        ))}
      </div>
    </div>
  )
}

export default function Landing({ quality }: { quality: Quality }) {
  const [mode, setMode] = useState(0)
  const [inspectorMode, setInspectorMode] = useState<InspectorMode>('surface')
  const [activeStage, setActiveStage] = useState(0)
  const stageRef = useRef(0)
  const ref = useRef<HTMLDivElement>(null)
  const workflowRef = useRef<HTMLElement>(null)
  const trackRef = useRef<HTMLDivElement>(null)
  const drawer = useRef<HTMLDialogElement>(null)
  const still = quality === 'reduced'

  useStory(ref, still)

  // GSAP ScrollTrigger horizontal pipeline progression (cleaned up on unmount)
  useEffect(() => {
    if (still || !workflowRef.current || !trackRef.current) return
    const mm = gsap.matchMedia()
    mm.add('(min-width: 901px) and (min-height: 680px)', () => {
      const track = trackRef.current!
      const totalShift = () => Math.max(0, track.scrollWidth - window.innerWidth)
      const tween = gsap.to(track, {
        x: () => -totalShift(),
        ease: 'none',
        scrollTrigger: {
          trigger: workflowRef.current!,
          start: 'top top',
          end: () => `+=${Math.max(1200, totalShift() * 0.9)}`,
          pin: true,
          scrub: 0.6,
          invalidateOnRefresh: true,
          onUpdate: (self) => {
            const idx = self.progress * (pipelineStages.length - 1)
            stageRef.current = idx
            setActiveStage(Math.round(idx))
          },
        },
      })
      return () => {
        tween.kill()
      }
    })
    return () => mm.revert()
  }, [still])

  const links = (
    <nav aria-label="Explore RoadSense" onClick={() => drawer.current?.close()}>
      <a href="#overview">Overview</a>
      <a href="#problem">Problem</a>
      <a href="#pipeline">Pipeline</a>
      <a href="#technology">Geometry</a>
      <a href="#mapping">Mapping</a>
    </nav>
  )

  return (
    <div className="story" ref={ref}>
      {/* SECTION 1 — Cinematic 3D Introduction */}
      <section id="overview" className="opening">
        <div className="scene" aria-hidden="true">
          <Suspense fallback={<div className="fallback"><PrintPlate index={mode} /></div>}>
            <RoadEnvironment3D
              mode={mode}
              quality={quality}
              fallback={<PrintPlate index={mode} />}
            />
          </Suspense>
        </div>

        <header className="mast">
          <Brand />
          {links}
          <Link className="btn launch" to="/live">
            Live detection <ArrowUpRight />
          </Link>
          <button
            aria-label="Open menu"
            className="icon"
            onClick={() => drawer.current?.showModal()}
          >
            <Menu />
          </button>
        </header>

        <dialog className="drawer" ref={drawer} aria-label="Navigation">
          <div className="between">
            <Brand />
            <button
              className="icon"
              aria-label="Close menu"
              onClick={() => drawer.current?.close()}
            >
              <X />
            </button>
          </div>
          {links}
          <div className="drawer-actions">
            <Link className="btn launch" to="/live" onClick={() => drawer.current?.close()}>
              Live detection <ArrowUpRight />
            </Link>
            <Link className="text-link" to="/workspace" onClick={() => drawer.current?.close()}>
              Command Center <ArrowUpRight />
            </Link>
          </div>
        </dialog>

        <div className="lead">
          <p className="caption">
            <span className="stripes" />
            Road surface intelligence
          </p>
          <h1>
            Read the road.
            <br />
            <span>Frame by frame.</span>
          </h1>
          <p className="intro">
            A computer vision and geospatial platform for real-time pothole detection using your
            device camera, tracked observations, and verified location provenance.
          </p>
          <div className="row">
            <Link to="/live" className="btn launch">
              Open live detection <ArrowUpRight />
            </Link>
            <Link to="/workspace" className="how">
              Command center <ArrowUpRight />
            </Link>
            <a className="how" href="#pipeline">
              Pipeline <ArrowDown />
            </a>
          </div>
        </div>

        <div className="scene-foot">
          <a className="caption" aria-label="Scroll to explore" href="#problem">
            <ArrowDown /> Scroll to explore
          </a>
          <div className="studies">
            <span aria-live="polite" className="caption">
              <span className="study-title">Decorative 3D study &nbsp; / &nbsp; </span>0{mode + 1}{' '}
              &nbsp; {studies[mode]}
            </span>
            <button
              aria-label="Previous 3D study"
              className="icon"
              onClick={() => setMode((mode + 2) % 3)}
            >
              <ArrowLeft />
            </button>
            <button
              aria-label="Next 3D study"
              className="icon"
              onClick={() => setMode((mode + 1) % 3)}
            >
              <ArrowRight />
            </button>
          </div>
        </div>
      </section>

      {/* SECTION 2 — The Road Intelligence Problem (Kinetic Type + Split-Screen) */}
      <section id="problem" className="problem" data-scroll>
        <div className="section-meta">
          <p className="caption">01 &nbsp; / &nbsp; The problem</p>
          <span className="caption">Driver assistance · Research prototype</span>
        </div>
        <h2>
          <span>A road defect passes</span>
          <span>in a split second.</span>
        </h2>
        <div className="problem-split">
          <div className="split-left">
            <p className="statement">
              Recording footage is easy. Turning transient frames into traceable, deduplicated
              geographical observations without inventing precision is the engineering problem.
            </p>
          </div>
          <div className="split-right">
            <ul className="principle-list">
              <li>
                <b>01</b>
                <span>No synthetic detections, routes, or fabricated hazard severities.</span>
              </li>
              <li>
                <b>02</b>
                <span>Camera-frame GPS is recorded as approximate with explicit accuracy bounds.</span>
              </li>
              <li>
                <b>03</b>
                <span>Detection confidence reflects model output, never collision probability.</span>
              </li>
            </ul>
          </div>
        </div>
      </section>

      {/* SECTION 3 — Horizontal-Scroll Detection Pipeline + Synchronized 3D Stage */}
      <section className="workflow" id="pipeline" ref={workflowRef} aria-label="Detection pipeline">
        <div className="pin-stage">
          <div className="pipeline-hud">
            <div className="pipeline-header">
              <span className="caption">
                02 &nbsp; / &nbsp; Detection pipeline &nbsp; — &nbsp; {pipelineStages[activeStage].code} of 07
              </span>
              <div className="pipeline-dots" role="tablist" aria-label="Pipeline stages">
                {pipelineStages.map((s, idx) => (
                  <button
                    key={s.code}
                    type="button"
                    role="tab"
                    aria-selected={idx === activeStage}
                    aria-label={`Stage ${s.code}: ${s.title}`}
                    className={idx === activeStage ? 'dot active' : 'dot'}
                    onClick={() => {
                      stageRef.current = idx
                      setActiveStage(idx)
                    }}
                  />
                ))}
              </div>
            </div>
            <div className="pipeline-canvas-wrap" aria-hidden="true">
              <Suspense fallback={null}>
                <PipelineStory3D stageRef={stageRef} still={still} />
              </Suspense>
            </div>
          </div>

          <div className="track" ref={trackRef}>
            {pipelineStages.map((stage, i) => (
              <article key={stage.code} data-scroll>
                <div className="copy">
                  <div className="stage-head">
                    <span className="caption">Stage {stage.code}</span>
                    <span className="stage-tag">{stage.status}</span>
                  </div>
                  <h2>{stage.title}</h2>
                  <p>{stage.body}</p>
                </div>
                <PrintPlate index={i} />
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* SECTION 4 — Interactive 3D Pothole Geometry Inspector */}
      <section id="technology" className="technology" data-scroll>
        <div className="tech-grid">
          <div className="tech-copy">
            <p className="caption">03 &nbsp; / &nbsp; Interactive geometry</p>
            <h2>
              Surface relief,
              <br />
              explained.
            </h2>
            <p>
              Inspect an illustrative 3D asphalt depression across mesh, wireframe, point-cloud, and
              detection-envelope views. Drag horizontally to orbit.
            </p>
            <p className="caveat">
              Explanatory geometry only. This visualization does not represent calibrated depth
              reconstruction or physical pothole measurements.
            </p>
            <div className="mode-bar" role="group" aria-label="Geometry representation">
              {inspectorModes.map((m) => (
                <button
                  key={m.id}
                  type="button"
                  aria-pressed={inspectorMode === m.id}
                  className={inspectorMode === m.id ? 'mode-btn active' : 'mode-btn'}
                  onClick={() => setInspectorMode(m.id)}
                >
                  {m.label}
                </button>
              ))}
            </div>
          </div>
          <div className="tech-viewer">
            <Suspense fallback={<div className="inspector-stage" />}>
              <PotholeInspector3D mode={inspectorMode} still={still} />
            </Suspense>
          </div>
        </div>
      </section>

      {/* SECTION 5 — Product Experience (Zero Fabricated Telemetry) */}
      <section className="product" data-scroll>
        <div className="product-copy">
          <span className="caption">04 &nbsp; / &nbsp; Operational workspace</span>
          <h2>Built for real inputs.</h2>
          <p>
            Every panel reflects live device permissions, connected service health, or stored
            records. Unavailable sources display explicitly instead of placeholder counts.
          </p>
          <div className="entry-links">
            <Link to="/live" className="text-link">
              <Camera /> Open Live Detection <ArrowUpRight />
            </Link>
            <Link to="/video" className="text-link">
              <FileVideo /> Open Video Analysis <ArrowUpRight />
            </Link>
            <Link to="/map" className="text-link">
              <MapPin /> Open Hazard Map <ArrowUpRight />
            </Link>
          </div>
        </div>
        <div className="sample">
          <VideoEntry />
          <ServiceStatus />
        </div>
      </section>

      {/* SECTION 6 — 3D Geographical Context & Application Entry */}
      <section id="mapping" className="mapping" data-scroll>
        <div className="sphere" aria-hidden="true">
          <Suspense fallback={null}>
            <Globe3D still={still} />
          </Suspense>
        </div>
        <div className="copy">
          <span className="caption">05 &nbsp; / &nbsp; Geospatial intelligence</span>
          <h2>
            A verified place
            <br />
            for each finding.
          </h2>
          <p>
            Live GPS updates stay strictly client-initiated via browser permissions. Only real
            associated observations appear on the MapLibre hazard map. The globe illustrates world
            geography, not service coverage.
          </p>
          <div className="row">
            <Link to="/map" className="btn launch">
              Explore hazard map <ArrowUpRight />
            </Link>
            <Link to="/workspace" className="how">
              Command center <ArrowUpRight />
            </Link>
          </div>
        </div>
      </section>

      <footer>
        <Link to="/live">
          Start live detection <ArrowUpRight />
        </Link>
        <div className="between">
          <Brand />
          <p className="caption foot-note">Driver assistance prototype · No automated control</p>
          <a href="#overview" className="text-link">
            Back to top <ArrowUp />
          </a>
        </div>
      </footer>
    </div>
  )
}
