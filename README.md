<p align="center">
  <img src="docs/images/banner.webp" alt="Seedshelf: catalog, lending and germination tests for seed libraries" width="100%">
</p>

<p align="center">
  <a href="https://github.com/lobojoel2003/Seedshelf/actions/workflows/ci.yml"><img src="https://github.com/lobojoel2003/Seedshelf/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/lobojoel2003/Seedshelf/actions/workflows/codeql.yml"><img src="https://github.com/lobojoel2003/Seedshelf/actions/workflows/codeql.yml/badge.svg" alt="CodeQL"></a>
  <a href="https://github.com/lobojoel2003/Seedshelf/releases/latest"><img src="https://img.shields.io/github/v/release/lobojoel2003/Seedshelf?label=release&color=2f6b3f" alt="Latest release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-AGPL--3.0--or--later-2f6b3f" alt="License: AGPL-3.0-or-later"></a>
  <img src="https://img.shields.io/badge/python-3.12%20%7C%203.13-3a7d4b" alt="Python 3.12 | 3.13">
  <img src="https://img.shields.io/badge/django-5.2%20LTS-3a7d4b" alt="Django 5.2 LTS">
  <a href="https://github.com/lobojoel2003/Seedshelf/pkgs/container/seedshelf"><img src="https://img.shields.io/badge/docker-ghcr.io%2Flobojoel2003%2Fseedshelf-e3b26b" alt="Docker image"></a>
</p>

<p align="center">
  <a href="https://codespaces.new/lobojoel2003/Seedshelf?quickstart=1"><img src="https://github.com/codespaces/badge.svg" alt="Try the Seedshelf demo in GitHub Codespaces" height="32"></a>
  &nbsp;
  <a href="https://render.com/deploy?repo=https://github.com/lobojoel2003/Seedshelf"><img src="https://render.com/images/deploy-to-render-button.svg" alt="Deploy a live Seedshelf demo to Render" height="32"></a>
  <br>
  <sub><b><a href="#try-the-demo">Try the demo</a></b>: a running Seedshelf with a sample seed library, in your browser. Sign in as <code>demo</code> / <code>seedshelf-demo</code>.</sub>
</p>

# Seedshelf

**Catalog, lending and germination tests for seed libraries.**

Seed libraries, usually run inside public libraries by staff and garden volunteers,
lend seed that borrowers grow out and return as saved seed. Volunteers need to know
what is in stock, which varieties come back, whether returned seed still sprouts,
and whether squash or corn may have crossed with a neighbor's plants. Most run on
paper sign-out sheets and spreadsheets.

Seedshelf replaces the clipboard with one small web app:

- 🏷️ **Every packet gets a printed label** with a QR code, variety, source, harvest year and germination rate.
- 🖐️ **Borrowers check out at a kiosk** with a library card or anonymously.
- 🔁 **Returning seed is a short guided form** that asks crop-specific questions (Was it hand-pollinated? How far from other squash?) and grades the return.
- 🌱 **A germination helper** walks volunteers through a 10-seed paper-towel test and updates the labels.
- 📊 **At season's end, a report** shows the most borrowed varieties, the return rate, and growers' notes on what thrived locally.

## Try the demo

[![Open the Seedshelf demo in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/lobojoel2003/Seedshelf?quickstart=1)

The button starts your own copy of Seedshelf in GitHub Codespaces, loaded with
*Riverbend Seed Library*: a fictional seed library with two seasons of loans,
returns, growers' notes and germination tests. The first start takes a minute or
two, then Seedshelf opens in a new browser tab.

- **Sign in** as `demo`, password `seedshelf-demo`.
- **Look around**: the dashboard's drop box and germination checks, a graded
  return under *Returns*, *Labels › Make labels* for a printable PDF, and the
  *Season report*.
- **Open the kiosk** from the sidebar to borrow seeds and walk through a return.
- **See what a packet's QR code opens**: the *QR page* button on any seed lot.

The demo runs in your own GitHub account, within its free monthly Codespaces
allowance, and stays private to you. To run it on your own computer instead, use the
[one-container Docker command](#one-container-sqlite) with `SEEDSHELF_LOAD_DEMO=1`.

### A live demo anyone can visit

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/lobojoel2003/Seedshelf)

The button deploys a public demo site to your [Render](https://render.com) account
on the free plan, using [`render.yaml`](render.yaml). Share its
`https://….onrender.com` address with your library, volunteers or funders.

- Visitors see a banner with the login, `demo` / `seedshelf-demo`. On a public
  demo it is an ordinary volunteer account: every staff screen works, but not the
  Django admin, so nobody can change the password or lock others out.
- The kiosk opens without enrolling a device, so visitors can borrow and return seeds.
- **It resets itself.** The demo keeps its data on the instance's temporary disk and
  loads a fresh sample library every time it starts. Render's free instances go to
  sleep after a while without visitors and restart on the next visit, which takes
  about a minute.
- It is for showing Seedshelf, not for real records. For a real seed library, use
  PostgreSQL and your own accounts, as in [Quick start](#quick-start).

---

## Contents

- [Why it matters](#why-it-matters)
- [A tour](#a-tour)
- [Quick start](#quick-start)
- [Configuration](#configuration)
- [Setting up a kiosk](#setting-up-a-kiosk)
- [Printing labels](#printing-labels)
- [How returns are graded](#how-returns-are-graded)
- [Koha integration](#koha-integration)
- [Architecture](#architecture)
- [Versions, builds and releases](#versions-builds-and-releases)
- [Development](#development)
- [Privacy](#privacy)
- [License](#license)

## Why it matters

[Wikipedia](https://en.wikipedia.org/wiki/Seed_library) counts over 450 seed
libraries worldwide, most in the US. In 2015, Pennsylvania applied its commercial
seed licensing, labeling and testing rules to the Simpson Library's seed library,
which "severely limited its operations" until the state ruled the law did not cover
noncommercial sharing
([Public Interest Law Center](https://pubintlaw.org/cases-and-projects/seed-libraries-in-pennsylvania-allowed-to-engage-in-free-seed-exchange/)).
**Clear records of source, year and germination are what keep a seed library
trusted**, and Seedshelf puts them on every packet.

What exists today falls short. Library catalogs can hold seeds as items, and a
[Koha plugin](https://github.com/sebastianomidolo/koha-seed-cataloguing) creates
seed-library records in the Koha catalog, but neither handles returns,
germination or labels. An R Shiny [SeedLibrary](https://github.com/joshstolz/SeedLibrary)
app exists, and gene bank software such as GRIN-Global is built for research
collections, not a branch library's seed drawer. Seedshelf is built for the drawer,
and [talks to Koha](#koha-integration) when you have it.

## A tour

### Labels with a QR code on every packet

Each lot gets a short code like `TOM-25-001`. Labels show the variety, crop and
botanical name, harvest year, source (or the neighborhood it was grown in),
germination rate with test date, and a **MAY BE CROSSED** flag where it applies.
The QR code opens the lot's public page on the borrower's phone.

<p>
  <img src="docs/images/label-sheet.webp" alt="A sheet of Avery 5160 packet labels with QR codes" width="64%">
  <img src="docs/images/label-thermal.webp" alt="A single 2.25 by 1.25 inch thermal label" width="33%">
</p>

| Stock | Format |
| --- | --- |
| Avery 5160 / 8160 (Letter, 30 per sheet) | PDF, with "skip used labels" for part-used sheets |
| Avery 5163 / 8163 (Letter, 4 × 2 in, 10 per sheet) | PDF |
| Avery L7160 (A4, 21 per sheet) | PDF |
| 2.25 × 1.25 in thermal roll (Zebra, Rollo, DYMO 30334) | PDF, one label per page |
| 62 × 29 mm thermal roll (Brother QL DK-11209) | PDF, one label per page |
| Zebra printers, 203 dpi | Raw ZPL II |

New lots and fresh germination results land in a **print queue**, so nobody has to
remember which packets need new labels.

<img src="docs/images/label-queue.webp" alt="The label print queue" width="100%">

### What the QR code opens

<img src="docs/images/qr-page-phone.webp" alt="The public lot page on a phone" width="300" align="right">

A mobile page for that exact lot: germination and harvest year at a glance, a
"sow a little thicker" hint for lower germination, where the seed came from and
how many generations it has been grown locally, seed-saving guidance for the crop
(isolation distance, how many plants to save from), notes from local growers, and
how to bring seed back.

Borrower names never appear on public pages; returned seed is credited to the
neighborhood it was grown in.

<br clear="right">

### A self-service kiosk

Install it on any tablet or library PC. Borrowers scan or type their library card,
or borrow anonymously with an optional ZIP code, tap the seeds they want (or scan a
packet's QR code with a USB scanner or the camera), and get a receipt code.

<p>
  <img src="docs/images/kiosk-home.webp" alt="Kiosk welcome screen" width="49%">
  <img src="docs/images/kiosk-borrow.webp" alt="Choosing seeds at the kiosk" width="49%">
</p>
<p>
  <img src="docs/images/kiosk-receipt.webp" alt="Kiosk receipt with a return code and seed-saving tips" width="49%">
  <img src="docs/images/kiosk-return-question.webp" alt="A crop-specific return question at the kiosk" width="49%">
</p>

- **Installable PWA**: full screen, its own icon, starts offline.
- **Keeps lending through Wi-Fi drops**: checkouts and returns go into an on-device
  outbox and sync when the network returns; the server de-duplicates them.
- **Idle reset**: "Still there?" after a configurable time, then back to the start.
- **Locked down**: only devices a volunteer has *enrolled* can open it, and they
  can't reach staff pages.

### Returns that ask the right questions

The return form adapts to how the crop is pollinated. Tomatoes and beans are asked
how close other varieties grew; squash, cucumbers and brassicas whether they were
hand-pollinated or caged, and if not, how far other plants of the same species
were; corn about bagging, isolation and how many plants were in the block. Every
return also asks about trueness to type, plant health and how dry the seed is.

Borrowers answer at the kiosk and drop the envelope in the box with its return
code; a volunteer opens it later, checks the grade and takes it in as a new lot
linked to the lot it was grown from.

<img src="docs/images/return-grading.webp" alt="A graded return awaiting intake" width="100%">

### A germination helper

Count out ten seeds, roll them in a damp paper towel, and Seedshelf does the rest:
the right temperature for the crop, a check schedule from its germination window,
a count to record on each check, and a result that sets the lot's rate, puts it on
the shelf (or retires it below your threshold) and queues new labels.

<img src="docs/images/germination-helper.webp" alt="The germination helper with a check schedule and sprouted seeds" width="100%">

### The season report

Packets lent, gardeners served, the return rate (and the report-back rate, which
counts growers who tell you how it went even without seed), the most borrowed
varieties, return rates by crop, return grades, germination results, and growers'
own notes on what thrived. Everything exports to CSV, and the page prints cleanly.

<img src="docs/images/season-report.webp" alt="Season report" width="100%">

### A dashboard of what needs hands today

Returns waiting in the drop box, germination checks due, labels to print, lots due
for a retest or past their typical seed life, varieties running low and loans past
due.

<img src="docs/images/dashboard.webp" alt="Staff dashboard" width="100%">

Lots keep their **lineage**, so a packet can say "grown out by local gardeners for
three seasons":

<img src="docs/images/lot-detail.webp" alt="A seed lot with its label preview and lineage" width="100%">

## Quick start

### Docker Compose (PostgreSQL)

```bash
git clone https://github.com/lobojoel2003/Seedshelf.git
cd Seedshelf
cp .env.example .env
```

Edit `.env`: set `SEEDSHELF_SECRET_KEY` (generate one with
`python3 -c "import secrets; print(secrets.token_urlsafe(50))"`), and add
`DJANGO_SUPERUSER_USERNAME` and `DJANGO_SUPERUSER_PASSWORD` for the first admin
account. Add `SEEDSHELF_LOAD_DEMO=1` to try it with a fictional seed library.

```bash
docker compose up -d
```

Open <http://localhost:8000>, sign in, and open the kiosk from the sidebar.

### One container (SQLite)

```bash
docker run -d --name seedshelf -p 8000:8000 \
  -e SEEDSHELF_SECRET_KEY="change-me-to-a-long-random-string" \
  -e SEEDSHELF_SECURE_COOKIES=0 \
  -e DJANGO_SUPERUSER_USERNAME=admin -e DJANGO_SUPERUSER_PASSWORD=change-me \
  -e SEEDSHELF_LOAD_DEMO=1 \
  -v seedshelf-data:/app/data \
  ghcr.io/lobojoel2003/seedshelf:latest
```

`SEEDSHELF_SECURE_COOKIES=0` is only for trying it over plain HTTP on your own
machine. Images are published for `linux/amd64` and `linux/arm64`, so a Raspberry
Pi 4 or 5 at the branch works too.

### Without Docker

Requires Python 3.12 or newer.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
.venv/bin/python manage.py migrate
.venv/bin/python manage.py createsuperuser
.venv/bin/python manage.py seedshelf_demo
.venv/bin/python manage.py runserver
```

For production, run `gunicorn seedshelf.wsgi` behind a reverse proxy with HTTPS,
set `SEEDSHELF_DEBUG=0` and run `python manage.py collectstatic`. Seedshelf serves
its own static files with WhiteNoise.

## Configuration

All settings come from environment variables (or `.env` during development).
Library-specific settings such as the name, loan limit, return month and
germination threshold are edited by staff under **Admin & settings › Library profile**.

| Variable | Default | Purpose |
| --- | --- | --- |
| `SEEDSHELF_SECRET_KEY` | none | Required unless `SEEDSHELF_DEBUG=1`. |
| `SEEDSHELF_DEBUG` | `0` | Development mode. Never in production. |
| `DATABASE_URL` | SQLite file | e.g. `postgres://user:pass@host:5432/seedshelf` |
| `SEEDSHELF_ALLOWED_HOSTS` | `localhost,127.0.0.1,[::1]` | Comma-separated host names. |
| `SEEDSHELF_CSRF_TRUSTED_ORIGINS` | empty | e.g. `https://seeds.example-library.org` |
| `SEEDSHELF_TIME_ZONE` | `UTC` | e.g. `America/New_York` |
| `SEEDSHELF_PUBLIC_URL` | request host | Address printed in label QR codes. |
| `SEEDSHELF_BEHIND_PROXY` | `0` | Trust `X-Forwarded-Proto` from your reverse proxy. |
| `SEEDSHELF_SSL_REDIRECT` | `0` | Redirect HTTP to HTTPS (`/healthz` is exempt). |
| `SEEDSHELF_HSTS_SECONDS` | `0` | HTTP Strict Transport Security max-age. |
| `SEEDSHELF_SECURE_COOKIES` | on unless debug | Send cookies over HTTPS only. |
| `SEEDSHELF_KIOSK_REQUIRE_ENROLLMENT` | `1` | Only enrolled devices can open the kiosk. |
| `SEEDSHELF_PUBLIC_DEMO` | `0` | Public demo mode: a banner with the demo login, and `seedshelf_demo --create-login` adds a non-admin `demo` account. Never on a real library's site. |
| `SEEDSHELF_LABEL_FONT`, `SEEDSHELF_LABEL_FONT_BOLD` | DejaVu Sans if installed | TrueType fonts for labels in non-Latin scripts. |
| `KOHA_*` | off | See [Koha integration](#koha-integration). |
| `WEB_CONCURRENCY` | `3` | Gunicorn workers in the Docker image. |

The Docker image also understands `SEEDSHELF_MIGRATE` (default `1`),
`SEEDSHELF_LOAD_DEMO` (with `SEEDSHELF_PUBLIC_DEMO=1` it also creates the demo
login), `DJANGO_SUPERUSER_USERNAME`, `DJANGO_SUPERUSER_PASSWORD` and
`DJANGO_SUPERUSER_EMAIL`. Health checks use `GET /healthz`, which reports the
version, build number and commit.

## Setting up a kiosk

1. On the tablet or PC, sign in as a volunteer and open **Integrations › Enroll a
   device** (or `/kiosk/enroll/`). Name it ("Front desk kiosk") and enroll.
2. Install it: Chrome or Edge's *Install app* / *Add to Home screen*. It opens full
   screen at `/kiosk/`.
3. Sign out. The kiosk keeps working; staff pages stay locked.
4. Optional: pin the app (Android screen pinning, iPad Guided Access, ChromeOS
   kiosk mode). USB barcode scanners that type like a keyboard work for both
   library cards and packet QR codes.

If the network is down for a long time, print a **paper sign-out sheet** from the
Loans page and enter it later with **Desk checkout**, where a scanner can scan
packet codes straight into the form.

## Printing labels

From the **Labels** page choose lots and copies (defaulting to packets on hand),
pick your stock, and print the PDF at **100% / actual size**. For a part-used
sheet, tell Seedshelf how many positions to skip. Or from the command line:

```bash
python manage.py seedshelf_labels --queue --output labels.pdf --mark-printed
python manage.py seedshelf_labels TOM-25-001 --copies 20 --format thermal-62x29 --output tomato.pdf
python manage.py seedshelf_labels --queue --format zpl-2.25x1.25 --output labels.zpl
lp -o raw labels.zpl   # send ZPL to a Zebra printer
```

## How returns are graded

The grade is a recommendation for the volunteer doing intake, who can change it.

| Grade | Meaning | What happens |
| --- | --- | --- |
| **A** · Library grade | Isolation and population guidelines met. | Germination test, then lend. |
| **B** · Good | A minor concern: fewer plants than ideal, some chaff, isolation unknown for a self-pollinating crop. | Germination test, then lend. |
| **C** · Grower's choice | May be crossed or off-type: too close to other squash, few corn plants, off-type plants, seed from a hybrid. | Lent with **MAY BE CROSSED** on the label. |
| **R** · Not accepted | Damp or moldy seed. | Declined; the borrower is asked to dry it and bring it back. |

The **crop guide** behind these questions covers 22 common garden crops
(pollination, isolation distance, minimum population, seed life, germination days
and temperature) using widely used home seed-saving guidelines. Staff can adjust
any value in the admin to match local practice.

## Koha integration

Optional, for libraries running [Koha](https://koha-community.org/):

- **Card check at the kiosk.** With `KOHA_API_URL` set, each card is looked up in
  Koha's REST API (`GET /api/v1/patrons?cardnumber=…`). Unknown, expired or
  restricted cards are turned away, and borrowers are greeted by first name.
  Authenticate with OAuth2 client credentials (`KOHA_CLIENT_ID`,
  `KOHA_CLIENT_SECRET`) or basic auth (`KOHA_USERNAME`, `KOHA_PASSWORD`), enabled in
  Koha under *Administration › System preferences › Web services*.
  If Koha is unreachable, `KOHA_FAIL_OPEN=1` (the default) lends anyway; set it to
  `0` to stop card checkouts instead.
- **Seeds in the OPAC.** **Integrations › Download MARCXML** exports one record per
  variety (record type *r*, with a link back to its Seedshelf page and item type
  `KOHA_ITEM_TYPE`, default `SEED`) for Koha's *Stage MARC records for import*.

The Integrations page has a **Test connection** button.

## Architecture

```mermaid
flowchart LR
    subgraph Devices
        K["Kiosk PWA<br/>(tablet / PC)"]
        S["Staff browser"]
        P["Borrower's phone<br/>(scans packet QR)"]
    end
    subgraph Seedshelf["Seedshelf (Django 5.2 + gunicorn + WhiteNoise)"]
        C["catalog<br/>crops · varieties · lots"]
        CI["circulation<br/>kiosk API · loans · returns · grading"]
        G["germination<br/>tests · counts"]
        L["labels<br/>PDF · ZPL · QR"]
        R["reports<br/>season · CSV"]
        I["integrations<br/>Koha · MARCXML"]
    end
    DB[("PostgreSQL<br/>or SQLite")]
    KO["Koha REST API"]
    K -- "JSON + offline outbox" --> CI
    S --> C & G & L & R & I
    P --> C
    Seedshelf --> DB
    CI -. "card check" .-> KO
```

```
seedshelf/
├── catalog/        Crop, Variety, SeedLot; crop guide data; public and staff catalog
├── circulation/    Borrower, Checkout, Loan, SeedReturn; questions & grading; kiosk API
├── germination/    GerminationTest, GerminationCount; the germination helper
├── labels/         label formats, PDF/ZPL rendering, print queue, sign-out sheet
├── reports/        season report and CSV exports
├── integrations/   Koha client and MARCXML export
├── core/           library profile, dashboard, search, demo data command
├── templates/      server-rendered pages (no front-end build step)
└── static/         CSS, kiosk and staff JavaScript, icons, PWA assets
```

## Versions, builds and releases

- **Versions** follow [Semantic Versioning](https://semver.org/); the version lives
  in `seedshelf/__init__.py` and every change is recorded in
  [CHANGELOG.md](CHANGELOG.md).
- **Build numbers** are the commit count on `main`, stamped into every image along
  with the commit SHA. A running Seedshelf shows `v1.0.0 · build 42` in the staff
  sidebar and reports both at `/healthz`.
- **Tags** are `vMAJOR.MINOR.PATCH`. Pushing one runs the release workflow, which
  checks that the tag, the package version and the changelog agree, runs the full
  CI, publishes the Docker image and creates the GitHub release with the wheel,
  sdist, a sample label sheet and SHA-256 checksums.

| Image tag | Points to |
| --- | --- |
| `ghcr.io/lobojoel2003/seedshelf:1.0.0` | an exact release |
| `:1.0`, `:1`, `:latest` | the newest release in that line |
| `:build-N` | a specific build |
| `:edge`, `:sha-abc1234` | the newest commit on `main` |

**CI/CD** ([`.github/workflows`](.github/workflows)): every push and pull request is
linted with Ruff, tested on Python 3.12 and 3.13 against PostgreSQL 16 (and SQLite),
checked for missing migrations and Django's production checklist, packaged as a
wheel that is installed and exercised in a clean environment, and built into a
Docker image that is started and smoke-tested. Pushes to `main` publish the `edge`
image for amd64 and arm64. CodeQL scans Python and JavaScript weekly and on every
change, and Dependabot keeps dependencies current.

To cut a release:

```bash
python scripts/bump_version.py 1.1.0
git commit -am "Release 1.1.0"
git tag -a v1.1.0 -m "Seedshelf 1.1.0"
git push origin main --follow-tags
```

## Development

```bash
make install     # .venv + dev dependencies + migrations
make demo        # fictional Riverbend Seed Library
make dev         # http://localhost:8000
make test        # pytest with coverage
make lint        # ruff
```

Tests run against SQLite by default; set `DATABASE_URL` to run them on PostgreSQL.
See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines and
[SECURITY.md](SECURITY.md) for reporting vulnerabilities.

## Privacy

Seedshelf is built around library privacy norms:

- Borrowing anonymously is on by default; the only optional detail asked is a ZIP
  code or neighborhood, for local reports.
- Public pages and labels never show borrower names. Returned seed is credited to
  "a library borrower" and the neighborhood where it was grown.
- CSV exports mask library card numbers.
- Kiosks only work on enrolled devices, and the kiosk API is not open to the internet.

## License

Seedshelf is free software under the
[GNU Affero General Public License v3.0 or later](LICENSE). If you run a modified
version for others over a network, you must offer them its source code.
