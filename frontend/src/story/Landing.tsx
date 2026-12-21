import { lazy, Suspense, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowUpRight, ArrowLeft, ArrowRight, ArrowDown, ArrowUp, Menu, X } from 'lucide-react'
import { Brand } from '../shared/Brand'
import { VideoEntry, ServiceStatus } from '../shared/Overview'
import { useStory } from './useStory'
import type { Quality } from '../app/motion'
import './story.css'

const Surface = lazy(() => import('./Surface'))
const Globe = lazy(() => import('./Globe'))
const studies = ['Terrain', 'Wireframe', 'Plan view']
const steps = [
  [
    'Choose a clip.',
    'Open an MP4 or WebM recording. Scrub through it locally before deciding whether to upload.',
  ],
  [
    'Inspect the surface.',
    'With a connected service, computer vision can flag possible potholes. Select a result to revisit the original frame.',
  ],
  [
    'Keep the context.',
    'An observation can be mapped only when its coordinates are verified. Other results stay available for review in the recording.',
  ],
]
function Print({ index }: { index: number }) {
  return (
    <div className={'plate p' + index} aria-hidden="true">
      <svg viewBox="0 0 520 420" fill="none" stroke="currentColor">
        {Array.from({ length: 54 }, (_, i) => {
          const j = i - 27
          const d = [
            `M${40 + i * 8} 460 C${620 - i * 3} 210 ${10 + i * 7} 180 ${252 + j * 2} -20`,
            `M-10 ${420 - i * 6} Q100 ${410 - i * 9} 250 ${300 - i * 4 + 62 * Math.sin(i * 0.13)} T540 ${340 - i * 6}`,
            `M260 ${196 - i * 4} C${278 + i * 6} ${150 - i * 5} ${350 + i * 4} ${250 + i * 3} 260 ${252 + i * 4} C${185 - i * 7} ${300 + i * 4} ${164 - i * 3} ${196 - i * 2} 260 ${196 - i * 4}`,
          ][index]
          return <path key={i} d={d} strokeWidth={i % 6 === 0 ? 1.5 : 0.65} />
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
  const [mode, set] = useState(0)
  const ref = useRef<HTMLDivElement>(null)
  const drawer = useRef<HTMLDialogElement>(null)
  const still = quality === 'reduced'
  useStory(ref, still)
  const links = (
    <nav aria-label="Explore RoadSense" onClick={() => drawer.current?.close()}>
      <a href="#overview">Overview</a>
      <a href="#workflow">How it works</a>
      <a href="#mapping">Mapping</a>
    </nav>
  )
  return (
    <div className="story" ref={ref}>
      <section id="overview" className="opening">
        <div className="scene" aria-hidden="true">
          <div className="fallback">
            <Print index={mode} />
          </div>
          <Suspense fallback={null}>
            <Surface quality={quality} mode={mode} />
          </Suspense>
        </div>
        <header className="mast">
          <Brand />
          {links}
          <Link className="btn launch" to="/workspace">
            Open workspace <ArrowUpRight />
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
            Review dashcam footage locally. Connect an analysis service to identify potholes and map
            verified hazards.
          </p>
          <div className="row">
            <Link to="/video" className="btn launch">
              Analyze video <ArrowUpRight />
            </Link>
            <a className="how" href="#workflow">
              How it works <ArrowDown />
            </a>
          </div>
        </div>
        <div className="scene-foot">
          <a className="caption" aria-label="Scroll to explore" href="#problem">
            <ArrowDown /> Scroll to explore
          </a>
          <div className="studies">
            <span aria-live="polite" className="caption">
              <span className="study-title">Surface study &nbsp; / &nbsp; </span>0{mode + 1} &nbsp;{' '}
              {studies[mode]}
            </span>
            <button
              aria-label="Previous illustration"
              className="icon"
              onClick={() => set((mode + 2) % 3)}
            >
              <ArrowLeft />
            </button>
            <button
              aria-label="Next illustration"
              className="icon"
              onClick={() => set((mode + 1) % 3)}
            >
              <ArrowRight />
            </button>
          </div>
        </div>
      </section>
      <section id="problem" className="problem" data-scroll>
        <p className="caption">01 &nbsp; / &nbsp; The problem</p>
        <h2>
          <span>A pothole passes</span>
          <span>in a split second.</span>
        </h2>
        <p>
          Finding that moment again can take a whole drive’s worth of footage. RoadSense brings the
          recording, the observation and its location together for review.
        </p>
      </section>
      <section className="workflow" id="workflow" data-scroll aria-label="How it works">
        <div className="pin-stage">
          <div className="track">
            {steps.map(([title, body], i) => (
              <article key={title} data-scroll>
                <div className="copy">
                  <p className="caption">
                    02 &nbsp; / &nbsp; Workflow &nbsp; — &nbsp; {i + 1} of 3
                  </p>
                  <h2>{title}</h2>
                  <p>{body}</p>
                </div>
                <Print index={i} />
              </article>
            ))}
          </div>
        </div>
      </section>
      <section className="product" data-scroll>
        <div>
          <span className="caption">03 &nbsp; / &nbsp; Command Center</span>
          <h2>Your workspace.</h2>
          <Link to="/workspace" className="text-link">
            Open workspace <ArrowUpRight />
          </Link>
        </div>
        <div className="sample">
          <VideoEntry />
          <ServiceStatus />
        </div>
      </section>
      <section id="mapping" className="mapping" data-scroll>
        <div className="sphere" aria-hidden="true">
          <Suspense fallback={null}>
            <Globe still={still} />
          </Suspense>
        </div>
        <div className="copy">
          <span className="caption">04 &nbsp; / &nbsp; Mapping</span>
          <h2>
            A place for
            <br />
            each finding.
          </h2>
          <p>
            Only verified positions from a connected service appear on the hazard map. The globe
            illustrates geography, not service coverage.
          </p>
          <Link to="/map" className="text-link">
            Explore the hazard map <ArrowUpRight />
          </Link>
        </div>
      </section>
      <footer>
        <Link to="/video">
          Analyze a video <ArrowUpRight />
        </Link>
        <div className="between">
          <Brand />
          <a href="#overview" className="text-link">
            Back to top <ArrowUp />
          </a>
        </div>
      </footer>
    </div>
  )
}
