#!/bin/sh
# Seedshelf container entrypoint.
#   SEEDSHELF_MIGRATE=0          skip database migrations on start
#   DJANGO_SUPERUSER_USERNAME/   create a first admin account
#   DJANGO_SUPERUSER_PASSWORD/
#   DJANGO_SUPERUSER_EMAIL
#   SEEDSHELF_LOAD_DEMO=1        fill an empty database with demo data
#                                (with SEEDSHELF_PUBLIC_DEMO=1, also the demo login)
set -eu

if [ "${SEEDSHELF_MIGRATE:-1}" = "1" ]; then
  python manage.py migrate --noinput
fi

if [ -n "${DJANGO_SUPERUSER_USERNAME:-}" ] && [ -n "${DJANGO_SUPERUSER_PASSWORD:-}" ]; then
  python manage.py createsuperuser --noinput --email "${DJANGO_SUPERUSER_EMAIL:-admin@example.org}" \
    || echo "Seedshelf: admin account not created (it may already exist)."
fi

if [ "${SEEDSHELF_LOAD_DEMO:-0}" = "1" ]; then
  if [ "${SEEDSHELF_PUBLIC_DEMO:-0}" = "1" ]; then
    python manage.py seedshelf_demo --create-login \
      || echo "Seedshelf: demo data not loaded (the database already has data)."
  else
    python manage.py seedshelf_demo || echo "Seedshelf: demo data not loaded (the database already has data)."
  fi
fi

if [ "${1:-gunicorn}" = "gunicorn" ]; then
  [ "$#" -gt 0 ] && shift
  exec gunicorn seedshelf.wsgi \
    --bind "0.0.0.0:${PORT:-8000}" \
    --workers "${WEB_CONCURRENCY:-3}" \
    --access-logfile - \
    --forwarded-allow-ips "${FORWARDED_ALLOW_IPS:-127.0.0.1}" \
    "$@"
fi

exec "$@"
