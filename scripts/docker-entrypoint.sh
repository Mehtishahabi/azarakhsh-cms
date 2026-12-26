#!/bin/sh
# Container start: migrate, seed, optional in-container scheduler, then gunicorn.
set -e
mkdir -p "${MEDIA_ROOT:-/app/media}" "${PRIVATE_MEDIA_ROOT:-/app/private_media}"
python manage.py migrate --noinput
python manage.py init_site
if [ "${RUN_SCHEDULER:-False}" = "True" ]; then
    # Single-container hosts (Liara): publish scheduled content every minute.
    (while true; do python manage.py publish_scheduled || true; sleep 60; done) &
fi
if [ "${USE_MEDIA_PROXY:-False}" = "True" ]; then
    export PORT="${PORT:-8000}" MEDIA_ROOT="${MEDIA_ROOT:-/app/media}"
    mkdir -p /tmp/horsheed-nginx/client /tmp/horsheed-nginx/proxy /tmp/horsheed-nginx/fastcgi /tmp/horsheed-nginx/uwsgi /tmp/horsheed-nginx/scgi
    envsubst '${PORT} ${MEDIA_ROOT}' < /app/deploy/nginx.liara.conf > /tmp/horsheed-nginx/nginx.conf
    nginx -t -c /tmp/horsheed-nginx/nginx.conf
    nginx -c /tmp/horsheed-nginx/nginx.conf -g 'daemon off;' &
    GUNICORN_BIND=127.0.0.1:8001
else
    GUNICORN_BIND=0.0.0.0:${PORT:-8000}
fi
exec gunicorn config.wsgi:application --bind "$GUNICORN_BIND" \
    --workers ${GUNICORN_WORKERS:-3} --timeout 120 --access-logfile -
