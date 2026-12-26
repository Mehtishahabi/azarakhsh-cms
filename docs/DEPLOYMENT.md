# Deployment guide

## Option A — Docker Compose

```bash
cp .env.example .env
# Edit .env: DJANGO_SETTINGS_MODULE=config.settings.production, DJANGO_DEBUG=False,
# DJANGO_SECRET_KEY=<64+ random chars>, DJANGO_ALLOWED_HOSTS=example.com, CSRF_TRUSTED_ORIGINS=https://example.com,
# SITE_URL=https://example.com, DB_* (DB_HOST is overridden to "db"), EMAIL_*, SECURE_SSL_REDIRECT=True, *_COOKIE_SECURE=True
docker compose up -d --build
docker compose exec web python manage.py create_admin --username admin --email you@example.com
```

Services: `db` (PostgreSQL 16, volume `pgdata`), `redis` (cache), `web` (Gunicorn; runs `migrate` + `init_site`
on start), `scheduler` (scheduled publishing every 60 s), `nginx` (static/media). Put TLS in front (host Nginx/
Caddy or a load balancer) or extend `deploy/nginx.docker.conf` with certificates. Secrets are only read from
`.env` at runtime; none are baked into the image.

## Option B — Linux + systemd + Nginx

```bash
sudo adduser --system --group horsheed
sudo -u postgres createuser horsheed_user -P && sudo -u postgres createdb -O horsheed_user horsheed_db
cd /srv/horsheed && git clone <repo> app && python3 -m venv venv && venv/bin/pip install -r app/requirements.txt
cd app && cp .env.example .env   # production values, chmod 600 .env
../venv/bin/python manage.py migrate && ../venv/bin/python manage.py collectstatic --noinput
../venv/bin/python manage.py init_site && ../venv/bin/python manage.py create_admin --username admin --email you@example.com
sudo cp deploy/horsheed.service deploy/horsheed-scheduler.* /etc/systemd/system/
sudo systemctl enable --now horsheed horsheed-scheduler.timer
sudo cp deploy/nginx.conf /etc/nginx/sites-available/horsheed && sudo ln -s ../sites-available/horsheed /etc/nginx/sites-enabled/
sudo certbot --nginx -d example.com && sudo systemctl reload nginx
```

Add a daily cron for `purge_personal_data` and `scripts/backup.sh` (see BACKUP_RESTORE.md).

## Updating

```bash
git pull && venv/bin/pip install -r requirements.txt
venv/bin/python manage.py migrate && venv/bin/python manage.py collectstatic --noinput
sudo systemctl restart horsheed
```

## Health & logs

- `GET /health/` → `{"status":"ok"}` when the database is reachable (used by Docker HEALTHCHECK).
- Set `LOG_DIR` to enable rotating file logs; Gunicorn access logs go to stdout/journal.

## Security checklist

- [ ] `DJANGO_DEBUG=False`, long random `DJANGO_SECRET_KEY` (production settings refuse weak keys)
- [ ] `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `SITE_URL` set to the real domain (https)
- [ ] HTTPS enforced: `SECURE_SSL_REDIRECT`, secure cookies, HSTS (preload only when ready)
- [ ] `DJANGO_ADMIN_URL` changed from default
- [ ] `.env` mode 600, owned by the service user; not in git
- [ ] `private_media` outside any Nginx `location` (resumes are permission-checked downloads only)
- [ ] Nginx denies `.html/.svg/.js` under `/media/`; `client_max_body_size` matches `MAX_VIDEO_UPLOAD_SIZE`
- [ ] SMTP configured; test with a contact form; notification emails set in Settings › Contact
- [ ] Backups scheduled and a restore tested
- [ ] `python manage.py check --deploy --settings=config.settings.production` clean
- [ ] `SEOSettings.block_all_crawlers` off on production, on for staging
- [ ] Replace every «[نمونه]» placeholder and fill real company data before going public
