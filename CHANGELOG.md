# Changelog

All notable changes to this SDK are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versioning: [SemVer](https://semver.org/).

## [Unreleased]

## [0.1.0] - TBD
### Added
- Initial release: single verify, bulk verify (async job), job status + results, usage, ping.
- Typed models (both EmailZeno + Emailable-compatible fields) and typed error taxonomy.
- GET-only auto-retry with backoff; HTTPS-enforced base URL.
- `autoresponders.*` sub-namespace (list connections, list lists, push job, get push).
- Helpers: `result.is_deliverable()` / `is_risky()` / `is_valid()`, `wait_for_job()`.
