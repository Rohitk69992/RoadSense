# Responsive and accessibility checks

Playwright Chromium exercised 1920, 1440, 1280, 1024, 768, 390, 360 and 320 CSS pixels on the landing and six application routes. Workspace tests also visited 820. There was no unintended document overflow in these checks. Landing assertions included brand, headline and primary link bounds. A separate 360 px dark Settings review with larger text measured 360 px of document width.

Desktop and mobile navigation assertions cover all six workspace destinations. The menu uses a modal dialog and a close control. Tests cover keyboard activation, route focus, compact menu navigation, native mobile reading, motion preferences, absent canvas contexts, illustration steps and the horizontal workflow. The service status, severity, availability and measurement states use words. File input is reachable via a button. Motion leaves essential information and media evidence available.

Axe checks on landing and each clean workspace page used wcag2a, wcag2aa, wcag21a, wcag21aa and wcag22aa tags. No violations were reported in those scans. They do not certify WCAG conformance. Screen reader sessions, other browser engines, physical touch devices and every connected state have not been independently assessed.
