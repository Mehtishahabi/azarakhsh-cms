# Horsheed Taban Energy Paydar — Corporate Website + CMS

Corporate website and custom CMS for **هورشید تابان انرژی پایدار**, designed and developed by
**پردازش اطلاعات شهاب (Shahab Software)** — https://shahabsoftware.com

Django · Django Templates (server-rendered, RTL, Persian) · PostgreSQL · custom dashboard at `/dashboard/`.

## Quick start (local development)

```bash
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                  # set DJANGO_SECRET_KEY and DB_* values
# PostgreSQL is the default. For a quick local run without PostgreSQL set USE_SQLITE=True in .env.
python manage.py migrate
python manage.py init_site                            # roles, settings, menus, homepage structure (idempotent)
python manage.py create_admin --username admin --email you@example.com   # prompts for a password
python manage.py runserver
```

- Public site: http://localhost:8000/
- Dashboard: http://localhost:8000/dashboard/
- Django admin (backup tool): `/${DJANGO_ADMIN_URL}` (default `/django-admin/`)

There is **no default admin password**. `create_admin` asks for one (or reads `ADMIN_PASSWORD` with `--noinput`)
and enforces the password validators.

## Tests

```bash
USE_SQLITE=True python manage.py test tests --settings=config.settings.test
```

59 tests cover the critical acceptance scenario (spec §34) end-to-end through real HTTP endpoints, RBAC,
IDOR, CSRF, privilege escalation, upload content-sniffing, sanitizer/XSS, publishing workflow & scheduling,
draft isolation, revisions, SEO output (sitemap, robots, canonical, JSON-LD), redirects (loop/open-redirect),
forms (honeypot, rate limit, mail failure), CSV export, menus, theme validation and Jalali dates.

## Management commands

| Command | Purpose |
|---|---|
| `init_site` | Idempotent base data: roles, singletons, header/footer menus, reference-structured homepage, draft system pages |
| `setup_roles` | Create default roles (never overwrites customised roles) |
| `create_admin` | Create the initial Super Administrator securely |
| `publish_scheduled` | Finalise scheduled publishing (run every minute: systemd timer / docker `scheduler`) |
| `purge_personal_data [--dry-run]` | Apply the personal-data retention policy |
| `load_reference_demo [--remove]` | **Dev only.** Fill the homepage with the reference site's own texts, images and videos (downloaded into the media library, fully editable). `--remove` deletes all of it and restores the neutral homepage |

### Reference demo content (development only)

```bash
python manage.py load_reference_demo      # needs curl + internet; refuses to run when DEBUG=False
python manage.py load_reference_demo --remove
```

The demo uses Nutella®/Ferrero trademarks, photos and videos. It exists so the homepage can be compared 1:1
with the reference while developing. The dashboard shows a warning while it is loaded; replace or remove it
before any public deployment.

## Documentation

- [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) — production install (Docker Compose or systemd + Nginx), security checklist
- [docs/BACKUP_RESTORE.md](docs/BACKUP_RESTORE.md) — backup & restore of database and media
- [docs/PANEL_GUIDE.md](docs/PANEL_GUIDE.md) — راهنمای استفاده از پنل مدیریت (فارسی)
- [docs/REFERENCE_ANALYSIS.md](docs/REFERENCE_ANALYSIS.md) — analysis of the reference homepage and section mapping
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — apps, models, permissions, page builder
- [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) — phases, status, open items
