# 02 — Design System

## Visual Identity
- Monochromatic automotive/industrial editorial language with zero orange branding, zero neon accents, and zero decorative rainbow or purple-blue gradients.
- Implemented in `frontend/src/styles/theme.css`, `app.css`, `workspace.css`, and `story/story.css`.

## Color Tokens
- **Core monochrome scale:** near-black (`#060606`), carbon (`#0d0d0d`), graphite (`#161616`), charcoal (`#242424`), night line (`#313131`), neutral grey (`#696964`), silver (`#d4d4cf`), steel (`#c2c2bd`), paper (`#f4f4f1`), white (`#fafaf8`).
- **Light theme:** `--page: #f4f4f1`, `--ink: #101010`, `--surface: #fcfcfa`, `--muted: #52524e`, `--line: #cdcdc8`.
- **Dark theme (`data-theme="dark"`):** `--page: #0b0b0b`, `--ink: #f4f4f1`, `--surface: #141414`, `--muted: #b1b1ac`, `--line: #313130`.
- **Semantic colors (reserved for genuine states only):** `--ok` (active connection/live boxes), `--warn` (experimental driver-assistance notice), `--danger` (errors/high severity/alerts).

## Typography (Locally Hosted via `@fontsource`, Zero External Requests)
- **Display / editorial headings:** `Space Grotesk Variable` (`--font-display`)
- **Operational UI body:** `Inter Variable` (`--font-sans`)
- **Coordinates, timestamps, telemetry, annotations:** `IBM Plex Mono` (`--font-mono`, `font-variant-numeric: tabular-nums`)

## Layout Principles
- Architectural hairline dividers (`1px solid var(--line)` / `var(--ink)`), sharp `2px` radii, flat high-contrast panels, asymmetrical split-screen layouts, restrained negative space, and responsive collapse at `1024px`, `900px`, `640px`, and `560px`.
