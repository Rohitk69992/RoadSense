# RoadSense design system

The layout pairs a fixed midnight navigation rail with a light work area. A compact drawer replaces the rail on tablets. A single original landscape illustration anchors the launch actions. The illustrated test track is confined to simulation. Both scenes and the road mark are local SVG assets.

| Token group | Use |
| --- | --- |
| Inter Variable, 14 px base, 16 px larger text | 1.55 rem page title, 1.16 rem panel headings, tabular timing |
| --page, --surface, --ink, --muted, --line | Light and dark surfaces, body text and dividers |
| --color-ember, --accent, --tint | Primary drive controls, selected navigation and links |
| --good, --high, --medium, --low with background pairs | Connectivity and severity labels |
| --gap, --gutter, --radius, --shadow | 20 px default section gaps, fluid gutters, 14 px panel corners and restrained elevation |
| --ease, --focus | 160 ms interaction transitions and a visible keyboard outline |

Use the shared Panel, EventRow, Severity, Risk, Toggle and Export controls. Provide a descriptive name for every icon-only action. High, medium and low risk use words, red/amber/blue and H/M/L map symbols. Distance marked with a tilde is uncalibrated. A dash denotes unavailable telemetry. Avoid treating a missing measurement as zero.

The large layout uses two columns with a wider primary panel. Below 1001 px the drawer takes over. At 760 px the content stacks. Keep dense comparison tables in a keyboard-focusable scroll region. Live video and warning geometry always use the contained source rectangle. Motion is limited to short view transitions and native control feedback.
