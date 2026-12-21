# 03 — 3D Rendering Architecture

All landing 3D scenes are genuine GPU-accelerated WebGL rendered with `three@0.188.0`, `@react-three/fiber@9.8.2`, and `@react-three/drei@10.7.9`. Zero decorative WebGL runs on `/workspace`, `/live`, or any operational route (scenes unmount on route navigation).

## Modules (`frontend/src/story/webgl/`)
1. **`WebGLBoundary.tsx`**: Feature detection (`canUseWebGL()`) and React error boundary falling back cleanly to architectural SVG plates when WebGL is unavailable, context-lost, or `prefers-reduced-motion` is enabled.
2. **`RoadEnvironment3D.tsx` (Scenes A & B — Hero Road + GPU Particle Morphing)**
   - Procedural curving highway ribbon (`BufferGeometry`) with locally generated 512×512 canvas asphalt texture (zero external image URLs), flanking terrain mesh with deterministic ridges, fog depth, and directional/rim lighting.
   - Custom GLSL `ShaderMaterial` `THREE.Points` system morphing `9,000–15,000` particles smoothly via `uMorph` between: (0) 3D road corridor scan, (1) illustrative pothole depression cavity point cloud, and (2) concentric technical detection lattice.
   - Cursor parallax damping, scroll-driven camera elevation, `IntersectionObserver` + `document.hidden` frame suspension, `webglcontextlost` recovery, and explicit geometry/texture disposal on unmount.
3. **`PotholeInspector3D.tsx` (Scene C — Interactive Pothole Geometry)**
   - Procedural monochromatic depression mesh with vertex-color shading, `OrbitControls` (pan & scroll-zoom disabled to prevent scroll hijacking), and mode switches: `Surface`, `Wireframe`, `Point cloud`, `Detection bounds`.
   - Explicitly labelled explanatory geometry only — NOT calibrated physical depth reconstruction.
4. **`PipelineStory3D.tsx` (Scene D — Scroll-Driven Pipeline Transformation)**
   - Lightweight WebGL stage morphing between frame plane, detection wireframe prism, tracking ribbon, geospatial grid, and marker pulse synchronized to the 7-stage horizontal ScrollTrigger timeline.
5. **`Globe3D.tsx` (Optional Geographical Introduction)**
   - Real 3D `SphereGeometry` with Natural Earth `land.ts` `Points` `BufferGeometry`, graticule wireframe, and gentle rotation. Explicitly notes it illustrates world geography, not service coverage.

## Operational Resource Isolation
- Operational routes (`/live`, `/workspace`, `/video`, `/map`, `/trips`, `/alerts`, `/settings`) contain zero landing WebGL canvases.
- Lazy-loaded via `React.lazy()` so Three.js chunks are never loaded during operational Live Detection sessions.
