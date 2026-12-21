# 13 — Performance Benchmarks

All numbers below were **genuinely measured** on this machine (AMD Ryzen 5 5600H, NVIDIA RTX 3050 Laptop GPU 4 GB VRAM occupied by active `EXP-002` training at ~3349/4096 MiB, 16 GB RAM). No benchmark values were fabricated or extrapolated.

## Backend YOLO11n CPU Inference (`EXP-001-LOCAL-CONT/best.pt`, read-only)
- Execution mode: `cpu` (GPU explicitly preserved for active `EXP-002` training)
- Model load + single warmup time: `8.38 s`
- Process RAM: `33.1 MB → 281.9 MB` (`+248.8 MB` RSS)

| Input Resolution | Samples | Mean Latency (ms) | p50 Latency (ms) | Min (ms) | Max (ms) | Measured Throughput (FPS) |
| --- | --- | --- | --- | --- | --- | --- |
| 3840 × 2160 (`H4__validation__*`) | 10 | `365.05` | `251.07` | `150.40` | `1042.35` | `2.74` |
| 640 px capped (live WS capture size) | 10 | `234.64` | `218.65` | `110.33` | `361.99` | `4.26` |

Historical RTX 3050 in-memory GPU reference from `C:\final_year_project\artifacts\evaluation\EXP-001-LOCAL-CONT\common_eval_val.json` (measured prior to `EXP-002` training, NOT re-run here): `15.827 ms` mean, `14.054 ms` p50, `25.338 ms` p95, `63.18 FPS`.

## Real Validation Image Detections (Sample Pass, `conf >= 0.25`)
- `H4__validation__20000__f1cca2.jpg`: `1` detection (`max_conf = 0.3482`)
- `H4__validation__20002__2a9596.jpg`: `1` detection (`max_conf = 0.2538`)
- `H4__validation__20003__265126.jpg`: `1` detection (`max_conf = 0.3245`)
- Remaining 7 validation samples: `0` detections above `0.25` threshold.

## Frontend Bundle Sizes (Measured from `vite build` output)
| Chunk / Asset | Raw Size | Gzipped | Loaded On |
| --- | --- | --- | --- |
| `index.html` | `0.62 kB` | `0.35 kB` | Entry |
| `index-*.js` (core React/Router/Motion/Zod) | `490.20 kB` | `157.54 kB` | Initial app shell |
| `index-*.css` (design tokens + workspace styles) | `33.23 kB` | `8.48 kB` | Initial app shell |
| `Landing-*.js` + `Landing-*.css` | `127.38 kB` + `11.42 kB` | `49.10 kB` + `3.28 kB` | `/` only (lazy) |
| `WebGLBoundary-*.js` (Three.js + R3F + Drei runtime) | `928.45 kB` | `244.78 kB` | `/` only (lazy) |
| `RoadEnvironment3D-*.js` | `7.83 kB` | `3.42 kB` | `/` only (lazy) |
| `PotholeInspector3D-*.js` | `18.55 kB` | `6.17 kB` | `/` only (lazy) |
| `PipelineStory3D-*.js` | `2.97 kB` | `1.37 kB` | `/` only (lazy) |
| `Globe3D-*.js` | `11.09 kB` | `4.24 kB` | `/` only (lazy) |
| `LiveMap-*.js` + `LiveMap-*.css` (MapLibre GL JS) | `1,006.60 kB` + `71.22 kB` | `267.59 kB` + `10.24 kB` | `/live`, `/map`, `/workspace` only (lazy) |
| `LiveDetection-*.js` | `22.95 kB` | `8.21 kB` | `/live` only (lazy) |
| `Analysis-*.js` | `6.11 kB` | `2.62 kB` | `/video` only (lazy) |
| `Home-*.js` | `2.18 kB` | `0.92 kB` | `/workspace` only (lazy) |
| `Trips-*.js` | `2.67 kB` | `1.08 kB` | `/trips` only (lazy) |
| `Alerts-*.js` | `7.23 kB` | `3.37 kB` | `/alerts` only (lazy) |
| `Settings-*.js` | `3.32 kB` | `1.39 kB` | `/settings` only (lazy) |

Key optimization: Three.js/R3F chunks (`928.45 kB` raw / `244.78 kB` gzip) never execute or download on `/live` or any operational route. `npm run build` completed in `4.39 s` and passed `audit-public.mjs` for all `68` emitted files.
