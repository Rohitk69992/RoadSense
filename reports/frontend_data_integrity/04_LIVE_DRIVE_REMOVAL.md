# Live Drive removal

Deleted features/Drive.tsx, services/camera.ts, services/audio.ts, shared/CameraSelect.tsx and api/stream.ts under frontend/src, plus public/track.svg and public/pass.svg. Removed the simulated scene, local camera controls, tone, session clock, socket retries, session gateway methods, drive navigation, dashboard action and exclusive CSS. No dependency was dedicated to this page. The shared router, Motion, icon, chart and mapping dependencies still have consumers.

The old path /drive has no registered route. The existing wildcard redirects unknown URLs to / using history replacement. A deployed static server must return index.html for SPA deep links. No replacement page was added.

Video file preview, normalized source boxes, tracking IDs, depth validation, map coordinates, notification acknowledgement and linked trip events remain independent of live capture. The browser tests verify the redirect, seven navigable views, local video playback and absence of drive links. Tests of removed camera and socket behavior were retired with the implementation.
