# Changelog

All notable changes to Seedshelf are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/). Every build also carries a build
number (the commit count on `main`), shown in the staff sidebar and at `/healthz`.

## [Unreleased]

## [1.1.0] - 2026-12-12

Two ways to try Seedshelf without installing anything: your own private demo in
GitHub Codespaces, or a public demo site on Render that resets itself.

### Added

- One-click demo in GitHub Codespaces (`.devcontainer/`), linked from the README.
- `seedshelf_demo --create-login` creates a `demo` login. It only runs in debug
  mode (as an admin account) or in public demo mode (as a volunteer account
  without admin rights), so the published password never reaches a real library.
- "Deploy to Render" button and `render.yaml` for a self-resetting public demo on
  Render's free plan.
- `SEEDSHELF_PUBLIC_DEMO` setting: a banner with the demo login on every page.

### Changed

- The Docker image's `SEEDSHELF_LOAD_DEMO=1` also creates the demo login when
  `SEEDSHELF_PUBLIC_DEMO=1` is set.
- More space under the sign-in button on the login page.

## [1.0.0] - 2026-12-10

The first release: everything a branch library's seed drawer needs, from the
packet label to the end-of-season report.

### Added

- **Catalog** of crops, varieties and seed lots. Every lot gets a short code
  (`TOM-25-003`), records its source, harvest year, grower's neighborhood and
  parent lot, so lineage is traceable across generations of local grow-outs.
- **Crop guide** for 22 common garden crops: pollination, isolation distance,
  minimum population, seed life and germination conditions, editable by staff.
- **Packet labels** with a QR code, variety, source, harvest year and
  germination rate, for Avery 5160/8160, 5163/8163 and L7160 sheets, 2.25 × 1.25 in
  and 62 × 29 mm thermal rolls, and raw ZPL for Zebra printers. A print queue
  collects new lots and fresh germination results; a part-used sheet can be reused.
- **Public QR page** for each lot with germination, lineage, seed-saving guidance
  and growers' notes, plus a public catalog of what is on the shelf.
- **Self-service kiosk** (installable PWA): borrow with a library card or
  anonymously, pick seeds by tapping or scanning packets, get a receipt code.
  Works through network drops with an on-device outbox; camera scanning where
  the browser supports it; idle reset; device enrollment keeps it locked down.
- **Guided return form** with crop-specific questions (hand-pollination,
  isolation, population, trueness to type, plant health, seed condition) that
  grades returned seed A, B, C ("may be crossed") or R, at the kiosk or desk.
  Volunteers take returns in as new lots linked to the lot they came from.
- **Germination helper** that walks volunteers through a 10-seed paper-towel test
  with a check schedule from the crop's germination window, records counts,
  updates the lot's rate and status and queues its labels for reprinting.
- **Season report**: most borrowed varieties, return and report-back rates,
  return grades, germination results and growers' notes, with CSV exports.
- **Koha integration** (optional): check library cards against the Koha REST
  API (OAuth2 or basic auth, fail-open or fail-closed) and export the catalog as
  MARCXML.
- Desk checkout, a printable paper sign-out sheet for kiosk downtime, borrower
  records, dashboard of work to do, `seedshelf_demo` and `seedshelf_labels`
  management commands.
- Docker image (amd64/arm64, non-root, health check), Docker Compose with
  PostgreSQL, CI on Python 3.12/3.13 with PostgreSQL and SQLite, CodeQL, and an
  automated release pipeline.

[Unreleased]: https://github.com/lobojoel2003/Seedshelf/compare/v1.1.0...HEAD
[1.1.0]: https://github.com/lobojoel2003/Seedshelf/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/lobojoel2003/Seedshelf/releases/tag/v1.0.0
