# Project rules — Horsheed CMS

- Stack: Django + Django Templates only (no React/Vue). PostgreSQL by default; SQLite only with `USE_SQLITE=True`.
- Secrets/env only via `.env` (django-environ). Never hardcode credentials.
- UI language Persian, `dir="rtl"`; all user-facing strings in Persian. Dates via `|jdate`, digits via `|fa_digits`.
- Brand values only via CSS variables from `ThemeSettings.css_variables()`; never hardcode brand colors in CSS.
- Icons: inline SVG via `{% icon "name" %}` (`apps/core/icons.py`). No emoji icons.
- Public content blocks must come from the DB (Page sections, settings, menus). No business copy in templates.
- New section type = add a `SectionType` in `apps/cms/sections.py` + template in `templates/components/sections/`.
  Templates are chosen only from the registry. Data must pass `SectionType.clean`.
- Every dashboard view: `@dashboard_view(module, action)` or a `Crud` subclass; scope child lookups to parents (IDOR).
  Permission map lives in `apps/accounts/permissions.py`. Mutations are POST + CSRF and logged via `apps.audit.models.log`.
- User HTML goes through `apps.core.sanitizer.sanitize_html`. Links through `apps.core.validators.validate_link`.
- Uploads go through `apps.media_library.services.validate_upload` (content sniffing).
- Public pages render `Page.published_sections` (snapshot) — never live draft rows.
- Do not invent company facts (certificates, capacities, addresses, stats). Use clearly marked «[نمونه]» placeholders.
- Tests: `USE_SQLITE=True python manage.py test tests --settings=config.settings.test` must stay green.
- Keep `IMPLEMENTATION_PLAN.md` updated with real status.
- Homepage design system = reference "n3" components (`static/css/n3.css`, `static/js/n3.js`, `n3_*.html`).
  Inside these, never put `dir="auto"` on positioned/flex containers (it flips logical insets); put it on inner text spans.
- Reference (Nutella) assets only via `load_reference_demo` (tracked in `DemoObject`); never hardcode them in templates/static.
