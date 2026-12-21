# Page implementation

| Route | Behavior |
| --- | --- |
| / | Command Center shows service, detector, camera enumeration, GPS status, recent hazards, a map and recent trips. The primary actions open Drive and Analysis. Device enumeration alone does not guarantee permission. |
| /drive | Choose a source, start, pause, resume, stop, toggle audio or enter supported fullscreen. The synthetic track demonstrates warnings, boxes, confidence, track IDs and distance. Browser camera is local preview only. Server camera uses a synchronized preview and event socket. Real FPS and latency require a service frame. |
| /video | Drop a file or browse. The client checks extension, MIME, nonzero size, a 500 MiB cap and playable metadata. Native playback stays local until an explicit API upload. Jobs support progress, cancellation, failure and retry. Seek using timeline markers or event rows. JSON contains filtered events and duration. |
| /map | Leaflet clusters nearby markers. Filter by severity, choose a marker or list item and inspect details. Missing coordinates stay in the list. Real map tiles require an explicit load action. Centering on the device requires permission. |
| /trips | Search titles, IDs and dates, filter by hazard presence and order by age or duration. Inspect an individual trip and its events. Missing distance remains unavailable. Export the selected trip as JSON. |
| /analytics | Select a metric for comparison and inspect the full registry table, dataset, split, source, status and metric provenance. Pending entries have no chart bars. |
| /alerts | Filter history, inspect risk, acknowledge alerts and check delivery state. Local visual/audio switches are immediate. Email and buzzer configuration use a separate submit action. |
| /settings | Configure camera, confidence, notification preferences, theme, larger text, motion and API origin. Check location permission explicitly and refresh service diagnostics. |

Exports contain a version and source marker. An exported trip can contain coordinates. Store it privately. Browser preferences reset on reload. Navigating away ends local drive playback and cancels pending analysis. These screens are for engineering evaluation. There is no validated on-road driver assistance in this phase.
