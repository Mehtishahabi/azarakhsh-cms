# Implementation plan & status

Legend: ✅ done & tested · 🟡 done, verified manually/partially · ⛔ blocked on client input

## Phase 1 — Analysis ✅
- Reference `nutella.html` analysed → [docs/REFERENCE_ANALYSIS.md](docs/REFERENCE_ANALYSIS.md) (section map, interactions).
- Fonts: ⛔ none supplied (only `nutella.html` was in the project root). Font manager built instead.
- Logo/images/videos of Horsheed: ⛔ none supplied. Branded placeholders render until uploaded.
- Design system: emerald `#087F5B` / gold `#D4A62C`, CSS variables, scroll-storytelling pattern (ui-ux-pro-max).

## Phase 2 — Foundation ✅
config/settings (base/development/production/test), env-based config, 15 apps, custom User, migrations.

## Phase 3 — CMS core ✅
Section registry (35 types, schema-validated), page builder (add/edit/duplicate/toggle/delete/drag-drop reorder),
draft snapshot publishing, revisions + restore, media library (sniffing, dedupe, WebP/thumbnail, usages, replace),
slider engine (image+video, tabs, mobile media), site/theme/font settings, menu builder (nested, DnD).

## Phase 4 — Dashboard ✅
Permission-aware sidebar, overview with real stats & charts, reports, activity log, generic CRUD (search, filters,
pagination, CSV export, workflow transitions), users, roles with permission matrix, session revocation, profile.

## Phase 5 — Public frontend ✅ / 🟡
Header (transparent/sticky/mega dropdown/search/drawer), footer (credit link to shahabsoftware.com), all section
templates, lazy video engine, reveal animations, reduced-motion support, responsive CSS.
Visual QA: homepage checked in headless Chromium (desktop + mobile). Inner pages (product, blog, careers,
contact) were smoke-tested for rendering but not visually reviewed screenshot-by-screenshot yet.

## Phase 5b — Exact reference homepage ✅
- 8 reference-style section types (`key_visual`, `banner_carousel`, `bento_grid`, `recipe_carousel`, `banner_single`,
  `ingredients`, `text_image_n3`, `story_carousel`) ported from the reference CSS; red fixed header with centered
  logo and mega menu; white footer with menu/legal rows; Montserrat + Vazirmatn self-hosted.
- Default homepage (`init_site`) uses this exact structure; `load_reference_demo` fills it with the reference's own
  content (36 assets via the media library) — dev only, removable, dashboard warning while present.
- Theme presets (Horsheed emerald/gold ↔ reference red/beige) in Appearance settings.
- Audio media kind (MP3 sniffing) for the hero music toggle; legal footer menu location.
- Visual QA done with Playwright at 1440×900 and 390×844 / 375×700 (screenshots compared section by section);
  fixed: RTL mirroring of hero dots, bento labels, ingredient PNG crops, drawer colors, mobile header overlap,
  theme CSS order (panel colors now always override stylesheet defaults).

## Phase 6 — Corporate modules ✅
Products (categories, specs, features, gallery, catalog, inquiry CTA), blog (categories, tags, TOC, related,
share), careers (positions, applications, private resumes), contact & cooperation forms, projects (toggle),
system pages (about, factory, process, quality, certificates, FAQ, galleries, privacy, terms) seeded as drafts.

## Phase 7 — SEO & performance ✅
Per-object SEO fields + SERP preview & counters, canonical, OG/Twitter, JSON-LD (Organization, WebSite,
BreadcrumbList, Article/NewsArticle, Product, FAQPage), sitemap index + sections, robots.txt, redirects (301/302,
loop & open-redirect protection, slug-change suggestion), noindex on search/tag pages.
Performance: select_related, cached settings/menus, lazy images with intrinsic size, WebP, deferred JS, lazy video.

## Phase 8 — Security & testing ✅
59 automated tests (see README). `check --deploy` clean (2 documented, intentional silences).

## Phase 9 — Production preparation ✅
Dockerfile, docker-compose (db, redis, web, scheduler, nginx), Nginx & systemd units, backup/restore scripts,
Liara (single container): `liara.json` (docker platform, disks for media/private), WhiteNoise for static, `SERVE_MEDIA`, `RUN_SCHEDULER` in `scripts/docker-entrypoint.sh`. 🟡 Image not built locally (Docker daemon off).
deployment / backup / panel guides.

## Open items / known limitations
1. ⛔ Client data: real logo, fonts, product list, specifications, certificates, contact details, legal texts.
2. 🟡 PostgreSQL was not available in the build environment (Docker daemon stopped, no psql); tests ran on SQLite.
   PostgreSQL-specific path (full-text search ranking in `core/views.py::_search_qs`) is untested here — run the
   suite once against PostgreSQL after deployment.
3. 🟡 Package index was unreachable, so nh3/bleach could not be installed; a stdlib allowlist sanitizer is used
   (tested). Video transcoding/AVIF are not implemented (no background worker/ffmpeg); originals + posters are used.
4. English language: model `language` fields + `LANGUAGES` are in place; no English content/UI translation yet.
5. Rich text editor uses `contenteditable`/`execCommand` (works in all current browsers; consider a maintained
   editor library later). All output is sanitized server-side regardless.

## Key decisions
- Draft isolation via published snapshot (editors can't change live pages without publish rights).
- For non-snapshot models (articles/products/…) users without publish rights cannot edit published items.
- Scheduled publishing is time-based at query level, so it is correct even if the scheduler is late.
- Analytics: daily aggregates only (no IP/cookies), staff/bots/DNT excluded.
- ✅ Header social icons (desktop, next to search) + copyright link phrase — managed in Dashboard › Header & Footer (`SocialLink.show_in_header`, `SiteSettings.header_show_social/copyright_link_*`); tests in `tests/test_header_footer.py`.
- ✅ Per-network custom icon upload (`SocialLink.custom_icon`, media library); `site:socials` cache now cleared on Social CRUD saves.
- ✅ Card text alignment (`text_align`: auto/right/center/left) on banner_carousel, banner_single, story_carousel.
- ✅ Custom code section (`custom_code`, group «سفارشی (کد)»): raw HTML/CSS/JS + typed variables (text/textarea/richtext/link/media/number/color/bool) via `{{ key }}` / `{{ key|raw }}`, `{{ root }}` scoping, backend data loop `{{#items}}…{{/items}}` (products/featured/articles/product categories); JS gets `root, vars, items`. Renderer `apps/cms/custom_code.py` (no Django template engine on user code). Gated by new perm `cms.custom_code_page` (`custom_code` in `SETTINGS_PERMS`; super/site admin for new roles — existing roles must be granted manually). Tests: `tests/test_custom_code.py`.
- ✅ Per-section custom CSS (`PageSection.custom_css`, in `STYLE_FIELDS` so it is snapshotted/published/restored): rendered after the section inside a `display:contents` scope `#sx-<id>`, `{{ root }}` → that selector; `</style` neutralized. Editable only with `cms.custom_code_page` (field disabled otherwise). Tests in `tests/test_custom_code.py`.
- ✅ banner_carousel responsive fix: card keeps reference aspect ratio (1 / .8) at all widths; long copy is clipped with a fade instead of overflowing the `overflow:hidden` box (was cut off at 768–1279px).
- ✅ Flexible page header: `HeroFieldsMixin` (`hero_style` default/classic/visual/none, desktop+mobile media, height) on Page, ProductCategory, ArticleCategory; `ListingHero` model for fixed routes (products, blog, projects, careers, contact, cooperation, search) managed at Dashboard › مدیریت محتوا › سربرگ صفحات فهرست. Resolution object → listing → classic via `{% page_hero %}` (`apps/cms/templatetags/cms_tags.py`); visual = full-width media with glass title (`page_hero_visual.html`). Categories fall back to their own video/image.
- ✅ Product card styles (`ThemeSettings.product_card_style`: modern [1:1, title on image, notch arrow], minimal [1:1, text below], classic); per-section override `card_style` on product_carousel / product_showcase. Tests: `tests/test_page_hero.py`.
- ✅ Article card uses the modern product-card language at 4/5: title/meta over a fade, category chip, arrow button at the inline-start corner. `templates/components/article_card.html`, end of `site.css`.
- ✅ Article detail redesign: centered header (pills, balanced dir=auto title, lead, meta bar), 21/9 cover (4/3 mobile), sticky TOC aside with active-heading highlight (collapses above body on mobile), per-block bidi in body (`data-auto-dir` → dir=auto, CSS plaintext fallback; code always LTR), icon share bar. Breadcrumb items wrapped in `<bdi>`. Mobile drawer type reduced.
- ✅ Product detail redesign: sticky 1:1 media viewer with thumbnails (main image + gallery), site-wide lightbox (`[data-lightbox]` in `[data-lightbox-group]`; keyboard, swipe, video) — gallery images previously had no click behaviour; feature tiles, content cards (description/specs/applications/benefits/video), branded inquiry band with restyled form card.
- ✅ Product detail mobile pass: fixed page-wide horizontal overflow (non-shrinking thumbnail strip widened the implicit grid column → `minmax(0,1fr)` + `min-width:0`); compact 2-col feature tiles and side-by-side CTAs on phones, inline spec rows, inquiry band with side gutters, related products 2-up with `.pc-modern` container-query sizing. Verified at 320/360/390/430/768 (no overflow), lightbox tap + swipe on touch.

- [x] فونت دست‌نویس قابل تنظیم: `ThemeSettings.handwrite_font_family` → متغیر `--font-handwrite` (برچسب‌های بخش اقلام شناور).
- [x] دستور `import_fonts <پوشه>` برای وارد کردن فونت‌ها از پوشه؛ ۲۰ فونت دست‌نویس از `fonts/` وارد شد.
- [x] نوع فیلد `font` در سکشن‌ها؛ بخش «مواد اولیه شناور» فونت برچسب برای کل بخش و برای هر برچسب دارد.

## به‌روزرسانی هورشید — آذر ۱۴۰۵
اطلاعات تأییدشده کارخانه، پنج محصول و چهار مقاله در سایت ثبت و روی لیارا منتشر شد. صفحه‌های معرفی، کیفیت، بسته‌بندی و پرسش‌های متداول منتشر شدند. بارگیری ویدیوها به تأخیر افتاد و لودر اضافه شد. سنجش میدانی سرعت و افزودن ویدیوی واقعی کارخانه همچنان نیازمند بررسی و محتوای مناسب است.

## صفحه اصلی سینمایی (روشن) — انجام‌شده ۱۴۰۵/۰۹/۲۸
- قالب «هورشید سینمایی» از نسخه zormand منتقل شد (`apps/core/themes.py`، `templates/themes/cinematic/`، `static/css|js/themes/`) بدون هیچ بخش/مدل/دکمه خودرو (`featured_vehicles`، دکمه فروشگاه هدر حذف شد).
- حالت روشن: `static/css/themes/cinematic-light.css` (فقط متغیرهای ThemeSettings).
- بخش‌های جدید: cine_hero, cine_frame, cine_split, cine_cta, cine_cards, cine_models, cine_signature, cine_notice.
- انتخاب/پیش‌نمایش قالب در «ظاهر سایت» داشبورد؛ مهاجرت‌ها: cms 0007، settings_manager 0007.
- محتوای صفحه اصلی با `python manage.py install_cinematic_home` از محتوای موجود ساخته شد؛ بخش‌های قبلی غیرفعال (قابل بازگشت) نگه داشته شدند.
