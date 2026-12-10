# Security policy

## Supported versions

Security fixes go into the latest minor release of the current major version.

| Version | Supported |
| ------- | --------- |
| 1.x     | Yes       |

## Reporting a vulnerability

Please report vulnerabilities privately through
[GitHub security advisories](https://github.com/lobojoel2003/Seedshelf/security/advisories/new)
rather than in a public issue. Include steps to reproduce and the version or
build number (shown at `/healthz`). You can expect an acknowledgement within a
week.

## Deployment checklist

- Set a long random `SEEDSHELF_SECRET_KEY` and keep `SEEDSHELF_DEBUG=0`.
- Serve Seedshelf over HTTPS and set `SEEDSHELF_BEHIND_PROXY=1`,
  `SEEDSHELF_SSL_REDIRECT=1` and `SEEDSHELF_HSTS_SECONDS` when behind a proxy.
- Keep `SEEDSHELF_KIOSK_REQUIRE_ENROLLMENT=1` so only enrolled devices can lend.
- Run `python manage.py check --deploy` after changing settings.
