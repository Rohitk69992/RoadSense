# Browser storage and isolation

## What existed

At 6551756 the development provider held trips, alerts, jobs and acknowledgements in a closure. TanStack Query was memory-only. Review of initialization, storage calls, service workers and caching found no persistent application key, object store, database, worker registration or Cache Storage entry for these records. Downloads were user-owned files outside browser storage.

## Migration by isolation

The corrected client has no import path from browser storage or legacy export files. Its session starts with an empty origin, no seeded records and no query persister. Only explicitly configured, validated resources can supply operational records. A reload discards former in-memory state. Current reports and old downloads remain outside the application data path.

There is no safe ownership signature for deleting existing keys. The migration does not call clear, delete databases, enumerate private profile data or remove user files. It preserves even positively labeled synthetic records in untrusted stores while making them unreachable. If an old tab is still open, reload the corrected build to replace its JavaScript. Previously downloaded files are not altered.

## Verification

The Playwright startup test inspected localStorage, sessionStorage, IndexedDB database names, Cache Storage and service worker registrations in fresh isolated origins. All five counts were zero. It then placed a clearly labeled legacy test record and unrelated preferences in the disposable browser, reloaded and verified the synthetic location did not render and the unrelated data remained. Both development and built preview passed. This verifies application behavior without inspecting or changing a personal browser profile.
