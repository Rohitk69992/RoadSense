# Runtime budget

| Automatic quality | Samples per side × rows including endpoints | DPR cap | Scheduled frame ceiling |
| --- | --- | --- | --- |
| High | 260 × 159 | 1.65 | 40 |
| Balanced | 176 × 116 | 1.25 | 30 |
| Reduced | 128 × 91 | 1 | Draw on change only |

These are drawing limits, not measured frame rates. Balanced applies below 900 px or when reported CPU concurrency is under six or device memory under four GiB. Either reduced-motion preference wins. Each sample is decorative and may add a smaller highlight. The surface backing size also caps the longer side at 2600 px. The globe has an 800 × 800 buffer. It redraws for scroll only while visible.

Lazy routes isolate the story. Surface and Globe are split imports. Intersection and resize observers, visibility checks, event cleanup, cancelled frames and finite interpolation prevent a permanent background loop. Canvas 2D uses static SVG linework behind the road and a static graticule behind the globe. The road exposes the fallback on context loss and redraws after restoration. There are no WebGL contexts, textures or geometry resources.

Validation uses one browser worker, CPU rendering and disabled GPU acceleration. No training command or GPU load was initiated. Dedicated GPU benchmarking on the training machine was deliberately deferred. No frame-rate or energy claim is made.
