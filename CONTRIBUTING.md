# Contributing to Seedshelf

Thanks for helping seed libraries run smoothly. Bug reports, crop data
corrections, translations and code are all welcome.

## Getting set up

```bash
git clone https://github.com/lobojoel2003/Seedshelf.git
cd Seedshelf
cp .env.example .env
make install       # creates .venv, installs dev dependencies, runs migrations
make demo          # loads a fictional seed library
make dev           # http://localhost:8000
```

Create a login with `.venv/bin/python manage.py createsuperuser`.

Or skip the setup: [open the repository in GitHub Codespaces](https://codespaces.new/lobojoel2003/Seedshelf),
which installs everything, loads the demo library and starts the server (sign in
as `demo` / `seedshelf-demo`).

## Before you open a pull request

```bash
make lint          # ruff check + format check
make test          # pytest with coverage (CI requires 90%+)
make check         # Django checks and missing-migration check
```

CI runs the same steps on Python 3.12 and 3.13 against PostgreSQL 16 and SQLite,
builds the wheel and the Docker image, and smoke-tests the container.

## Guidelines

- Keep the kiosk usable on a cheap tablet: big targets, one task per screen,
  no new JavaScript dependencies.
- Borrower privacy matters. Never show names on public pages, and collect only
  what a seed library needs.
- Seed-saving guidance in `seedshelf/catalog/migrations/0002_crop_reference_data.py`
  should cite widely used home seed-saving practice. Libraries can adjust it in
  the admin, so prefer conservative values.
- Add or update tests with every change, and a line under `## [Unreleased]` in
  `CHANGELOG.md` for anything users will notice.

## Releasing (maintainers)

```bash
python scripts/bump_version.py 1.1.0   # bumps seedshelf/__init__.py and dates the changelog
git commit -am "Release 1.1.0"
git tag -a v1.1.0 -m "Seedshelf 1.1.0"
git push origin main --follow-tags
```

The tag starts the release workflow: it verifies the tag, version and changelog
agree, runs the full CI, publishes `ghcr.io/lobojoel2003/seedshelf:1.1.0`
(plus `1.1`, `1`, `latest` and `build-N`) for amd64 and arm64, and creates the
GitHub release with the wheel, sdist, a sample label sheet and checksums.

## License

By contributing you agree that your contributions are licensed under the
GNU Affero General Public License v3.0 or later.
