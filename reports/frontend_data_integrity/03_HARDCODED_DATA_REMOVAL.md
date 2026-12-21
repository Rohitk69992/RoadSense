# Operational data removal

The entire development gateway was removed. No user-visible event is built from an index, clock, random value, geographic default or manually entered performance metric. The only operational time comparisons in browser state enforce source freshness. A clock reading from the selected video is media playback time.

| Surface | Current source and behavior |
| --- | --- |
| Command Center | Separate health and overview reads. No service selected on startup. Three readiness rows and one local video action. No camera or GPS claims. |
| Video Analysis | Real File metadata and native playback. Only a fresh, ready service can enable explicit upload. Results must pass job, detector version, source and clip bounds checks. |
| Hazard Map | Verified hazard GPS only. No default city or automatic first selection. A missing street name remains unavailable. Raw device coordinates are never used as detection coordinates. |
| Trip History | Verified trip collection. Title can fall back to the actual record ID. Missing distance, duration or event collection remains unknown. Only known event collections participate in hazard presence filters. |
| Model Analytics | Dated Git projection or a configured registry. Only supplied numeric measurements enter the chart. |
| Alert Center | Notification records with their associated events. Unread indication requires explicit unacknowledged status. Missing delivery state stays unknown. |
| Settings | Local display and accessibility choices. Remote changes require reported capability, fetched configuration and a verified response. |

The 500 MiB file limit, local threshold, map zoom, format strings, polling intervals and freshness window are application policy. A threshold of 0% means no display filter. It is never used as a missing confidence value. Risk words come from the service. Confidence is neither accuracy nor severity. Unvalidated monocular meters are withheld.
