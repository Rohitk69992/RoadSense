# 05 — Live Camera Architecture

Implemented in `frontend/src/services/camera.ts` and `frontend/src/features/LiveDetection.tsx`.

## Lifecycle & Capabilities
- Uses `navigator.mediaDevices.getUserMedia({ audio: false, video: ... })`.
- Prefers rear-facing camera (`facingMode: { ideal: 'environment' }`) when no explicit device ID is selected.
- Enumerates available cameras via `enumerateDevices()` after permission grant and supports live camera switching without restarting the page.
- Explicit user gesture required (`Start session` button); camera never activates silently on mount.
- Detects insecure context (`!window.isSecureContext`), unsupported APIs, `NotAllowedError` / `PermissionDeniedError`, `NotFoundError`, `NotReadableError` (in-use), `OverconstrainedError`, and mid-stream track `ended` (camera disconnect).
- Mirror toggle flips preview via CSS `scaleX(-1)` and passes `mirrored` to `LiveOverlay` so bounding boxes align identically.
- Releases all `MediaStreamTrack` handles on `Stop session` or route unmount (`useEffect` cleanup).

## Overlay Scaling (`frontend/src/shared/Overlay.tsx`)
- `transform()` computes exact letterboxed/pillarboxed `object-fit: contain` bounds in CSS pixels via `ResizeObserver`.
- Mirrors X coordinate as `1 - (b.x + b.w)` when mirrored preview is enabled.
- Removes stale bounding boxes automatically if no backend result arrives within `1500 ms`.
