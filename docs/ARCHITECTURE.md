# Architecture

## Apps (`apps/`)

| App | Responsibility |
|---|---|
| core | Abstract models (timestamps, authorship, publish workflow, SEO fields, singleton), HTML sanitizer, Jalali dates, icons, SEO builder, rate limit, middleware (security headers, maintenance), search, robots, errors, management commands |
| accounts | Custom `User` (session_version for revocation), `Role` (metadata over `Group`), RBAC map `permissions.py`, throttled login, password reset |
| audit | `AuditLog` + `log()`/`diff()` helpers |
| media_library | `MediaAsset`/`MediaFolder`, content-sniffing validation, SHA-256 dedupe, thumbnail + WebP variants, usage finder |
| settings_manager | `SiteSettings`, `ThemeSettings` (validated → CSS variables), `FontFamily`/`FontFile`, `SocialLink` |
| navigation | `Menu`/`MenuItem` (page/article/product/category/route/url links, 3 levels, hides unpublished targets) |
| seo | `SEOSettings`, `RedirectRule` (loop/open-redirect protection, 404-only middleware), sitemaps |
| sliders | `Slider`/`Slide` (image + video, mobile media, poster, timing, CTA) |
| cms | `Page`, `PageSection`, `PageRevision`, `Project`, **Section Type Registry** (`sections.py`), renderer |
| products / blog / careers / contacts | Domain modules + public views |
| analytics | Privacy-friendly `DailyPageView` aggregates |
| dashboard | Custom panel: generic permission-enforced CRUD (`crud.py`), page builder, media library, settings, users & roles |

## Page Builder

- `apps/cms/sections.py` declares each section type: key, label, group, **template (from registry only)**, and a
  schema of typed `Field`s (text, textarea, richtext, link, bool, int, select, icon, image, video, media,
  document, slider, product_category, article_category, list-with-item-fields).
- Content is stored in `PageSection.data` (JSONField) **only after schema validation** (`SectionType.clean`).
  Rich text is sanitized; links reject `javascript:` and protocol-relative URLs; choices are enforced.
- Appearance is chosen from fixed options (background token, spacing, alignment, animation, visibility) — no raw CSS.
- Dashboard form for a section is generated client-side from the schema (`static/js/section-editor.js`);
  the server re-validates everything.
- **Draft isolation:** public pages render `Page.published_sections` (a snapshot taken on publish). Editing
  sections never changes the live page until a user with `publish_page` publishes.
- Revisions: captured on publish and settings changes; restore writes a draft (publishing stays a separate right).
- Adding a section type: append a `SectionType` and create `templates/components/sections/<template>.html`.

## RBAC

`apps/accounts/permissions.py` maps module → actions (view/create/edit/delete/publish/unpublish/approve/export)
to Django permissions, plus settings permissions. Every dashboard view uses `dashboard_view(module, action)`
(backend 403), the sidebar is built from the same map, and object lookups are scoped to their parent (IDOR).
Users can't grant roles/permissions they don't hold; only superusers can touch superusers or developer branding.

## Publishing workflow

`draft → pending → approved → published → archived` via `dashboard/workflow.py` (permission-checked, audited).
Scheduled publishing: `publish_at` in the future keeps content hidden (`.live()` is time-based); the
`publish_scheduled` job finalises `published_at`, clears caches and audits.
