# 04 — Animation Implementation

## Primary Editorial Choreography
- **Horizontal scroll + synchronized 3D stage:** `gsap@3.15.1` + `ScrollTrigger` pins `#pipeline` on viewports `>= 901px × 680px` and scrubs across all 7 RoadSense stages (`gsap.matchMedia()` ensures full revert & native vertical stacking on mobile or reduced motion).
- **Kinetic type & text fill:** `.problem h2 span` slides horizontally while CSS `background-clip: text` sweeps fill driven by `--enter` from `useStory`.
- **Pixel wipe transitions:** `.wipe i` 48-cell grid masks reveal each pipeline architectural plate cleanly on scroll entrance.
- **Split-screen slide-in:** `.problem-split` separates problem statement and non-negotiable engineering principles.
- **Stacking & dashboard rise:** `.sample` rises subtly into view on `#product` without fake data.
- **Particle morph & displacement:** GLSL shader displacement and `uMorph` interpolation in `RoadEnvironment3D`.
- **Load-in sequence:** Staggered CSS entrance keyframes (`--curve: cubic-bezier(0.22, 1, 0.36, 1)`) on hero masthead, display headline, intro, and CTA row.
- **Grid beams:** Subtle CSS beam sweep across architectural plates driven by `--flow`.
- **3D Globe spin:** Continuous gentle rotation in `Globe3D` suspended off-screen via `IntersectionObserver`.

## Accessibility & Cleanup
- `data-quality="reduced"` and `@media (prefers-reduced-motion: reduce)` disable all animations, smooth scroll pinning, pixel wipes, and WebGL canvases, presenting static accessible content.
- All `ScrollTrigger` instances, listeners, timers, and WebGL buffers clean up on unmount.
- No scroll hijacking (`OrbitControls` disables zoom; ScrollTrigger uses native scrollbar).
