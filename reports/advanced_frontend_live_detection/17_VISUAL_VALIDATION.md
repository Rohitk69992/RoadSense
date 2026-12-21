# 17 — Visual Validation

Playwright Chromium screenshots were captured locally under `frontend/test-results/` (gitignored) and visually inspected via `read_file`:

| Screenshot | Verified Observations |
| --- | --- |
| `creative/hero.png` (1440×900) | True Three.js 3D curving asphalt highway + dashed center line + monochromatic wireframe terrain ridges; crisp Space Grotesk Variable display headline, hairline masthead, `Live detection` CTA, decorative study controls (`01 TERRAIN`). Zero orange, zero AI slop. |
| `creative/technology.png` (1440×900) | Interactive Three.js 3D monochromatic pothole depression mesh with vertex-shaded relief, mode toggle buttons (`SURFACE`, `WIREFRAME`, `POINT CLOUD`, `DETECTION BOUNDS`), and clear explanatory caveat. |
| `creative/mapping.png` (1440×900) | Rotating Three.js 3D Earth globe with Natural Earth dot-matrix continents and wireframe graticule, paired with clear geospatial disclaimer and action links. |
| `Command Center.png` & `Command Center-390.png` | Cohesive monochrome light workspace with Space Grotesk headings, IBM Plex Mono metadata, hairline dividers, `Live & Recorded Analysis` dark graphite panel, and truthful `Not configured` / `Not connected` states. |
| `Live Detection.png` | Clean operational layout with prominent amber-left-border research prototype safety strip, 4-column status bar (`Camera Off`, `Inference Unavailable`, `GPS Off`, `Database Unavailable`), dark camera viewport placeholder, and MapLibre map placeholder. |
| `Video Analysis.png` | High-contrast charcoal upload plate with dashed border and clean two-step numbered guide. |
| `Hazard Map.png` | Clean architectural grid empty state noting verified coordinates requirement and OpenStreetMap consent. |
| `Trip History.png`, `Alert Center.png`, `Settings.png` | Crisp alignment, sharp `2px` controls, readable Space Grotesk + Inter + IBM Plex Mono hierarchy, honest `Backend not configured` states, zero fabricated records. |
| `creative/landing-390.png` | Mobile hero fits cleanly inside `390px` viewport with zero horizontal overflow (`scrollWidth <= width` across `320px–1920px`). |

*Note:* Dark theme toggle (`data-theme="dark"`) is verified automatically in `story.spec.ts` and `settings.spec.ts`. Screenshots of physical live camera detections require user hardware.
