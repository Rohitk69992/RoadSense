# Performance and accessibility

## Rendering and lifecycle

React Router lazy-loads each feature. The analytics bundle and map library are independent route dependencies. Native video elements decode preview and recorded clips. A ResizeObserver tracks the viewport. For a source of size W by H inside A by B, use scale = min(A/W, B/H). Shift by half the unused width and height, then multiply each normalized coordinate by the scaled source dimension. DOM overlays use CSS pixels, so there is no extra device-pixel-ratio multiplier.

Live Drive coalesces incoming frames and samples the latest at most ten times per second. The timer label advances once per second. A session keeps the latest 100 unique events. The backend remains responsible for durable history and frame synchronization. A three-second silence clears overlays and closes the socket. Reconnect delays are 1, 2, 4, 8 and 16 seconds. A valid frame resets the budget. Pause, stop and unmount tear down the subscription.

Camera permission is requested on Start, never during initial load. Pause disables video tracks. Stop, navigation and page hide release them. Late permission results are stopped. Playback object URLs are revoked on replacement or unmount. Job cancellation aborts requests and polling. Maps disconnect their observer and remove the Leaflet instance. Audio is opt-in and uses a brief Web Audio tone.

## Interaction checks

Navigation provides a focusable skip link, a native modal drawer and route focus. Form controls have accessible names. Errors and warnings use alert or status roles. Text accompanies severity colors, map markers have a separate list and the registry table is an alternative to the chart. Native dialogs provide Escape dismissal. Dark mode, larger text and reduced motion are available in Settings. CSS honors OS motion preferences. The analytics chart animation is disabled.

Chromium was run sequentially with GPU acceleration disabled. The checks include desktop, tablet and narrow viewport layouts, automated WCAG A/AA scans and keyboard use of the mobile menu. These checks cannot establish full accessibility conformance. Test representative devices, assistive technologies and actual media performance before field use.
