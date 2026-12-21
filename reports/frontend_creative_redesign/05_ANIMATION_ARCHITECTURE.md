# Motion ownership

src/app/motion.ts defines timing, easing, staggering, intensity, quality selection, progress clamping and shared Motion entry and exit properties. CSS timing is centralized in theme.css. Motion for React handles view and notification entry. CSS handles type, wipe, grid and sectional movement. No scroll hijacking or additional animation libraries.

story/useStory.ts observes nearby sections, samples geometry on a scheduled animation frame and updates element-local CSS properties for progress, entry and traversal. Offscreen sections leave the active set. The canvases use their own bounded draw schedulers. React is not updated on each frame.

The system preference and application preference select static reading. Native scroll and links remain available. Notification layout runs only for validated records. Chart growth and panel assembly remain in owner/model-analytics, excluded from the public entry point.
