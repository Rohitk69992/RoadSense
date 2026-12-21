# Future FastAPI authorization contract

**Design only.** RoadSense has no authentication or live owner application in this phase. No route, query string, client flag or local credential can enable a private workspace here.

## Identities, sessions and permission checks

1. Verify identity server-side with a trusted identity provider or secure credential verifier. Require strong MFA for owner access and recent verification for sensitive actions. Public registration creates a regular user only. Reject privilege, subject and account ownership fields on signup and profile writes. Provision owner rights through a controlled, audited process outside self-service registration.
2. Use a managed, revocable server session over HTTPS. Use an opaque, high-entropy identifier in a host-only Secure, HttpOnly cookie with appropriate SameSite restrictions. Separate owner and user origins and cookie scope. Validate CSRF tokens and request origins for state changes. Limit CORS to trusted origins. Rotate identifiers at login and privilege transitions. Enforce idle and absolute expiry. Revoke on logout, credential resets and privilege changes. Clear cookies, queries, subscriptions and cached state. Reject replay of revoked sessions.
3. Default deny. Resolve the account and current entitlements from trusted server state on every request using FastAPI dependencies and enforce the resource policy again in services and database queries. Require explicit owner role **and** operation permission on each owner read or mutation. Treat routes, frontend guards, storage roles, request parameters and processing references as untrusted. Never bind arbitrary request fields to privileged database columns.
4. Scope reads, listings, map data, jobs, uploads, media, alerts, settings, downloads and exports to the verified user. Validate parent and child ownership, including queued work, streams and signed file grants. Administrative access to personal records requires a separate policy. Ensure expired access also stops outstanding streams and background deliveries.
5. Protect the private host, its bundles and private API separately from user assets. Authorize every file and endpoint. Prevent public caching of sensitive responses with private, no-store policies and isolated infrastructure. No direct report directories or public object-store listings. Return 401 without a valid session and 403 for insufficient rights, or a consistent 404 where resource existence is sensitive.
6. Audit privileged reads, attempted changes, denials and outcomes in access-controlled, tamper-resistant logs. Record actor, permission, resource, time, request correlation, reason and safe before/after version references. Redact credentials, tokens, locations, video and unnecessary personal data. Protect audit access and define retention and alerting.

## Permission groups to define before release

| Scope | Intended access |
| --- | --- |
| User application | Own records, analysis, maps, alerts, account and application preferences |
| Owner read | Registry, training monitoring, model versions, evaluation, comparison and dataset inventory |
| Owner changes | Separate grants for registration, dataset management, champion–challenger review, deployment, activation, rollback and global configuration |
| Owner operations | Infrastructure monitoring, application logs and administrative audit logs with independent grants |

Use [OWASP authorization guidance](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) for permission enforcement and [OWASP session guidance](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) for session lifecycle controls.

## Future release gate

Before enabling any access, exercise every method and delivery channel as anonymous, two different regular users, permitted and restricted owners, and expired or revoked sessions. Verify direct file access, forged role claims, cross-account identifiers, list filtering, ownership changes, CSRF rejection, session rotation, logout replay, role revocation, redacted audit events, deployment approval and rollback. Confirm public wire responses exclude internal metadata before delivery. These are future tests. Current browser tests exercise only absence from the client.

