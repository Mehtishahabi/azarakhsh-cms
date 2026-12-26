# Reference homepage analysis (`docs/reference/nutella.html`)

The homepage reproduces the reference's sections, layout, radii, typography and interactions as editable CMS
section types. The reference's own content (Nutella texts, logo, photos, videos) is **not** part of the code: it is
loaded only by the dev-only `load_reference_demo` command and can be removed in one step.

## Reference-style section types (exact components)

Ported from the reference CSS (`docs/reference/css/`, analysis only) into `static/css/n3.css`, `static/js/n3.js`
and `templates/components/sections/n3_*.html`. Tokens: card radius 1.25/1.875rem, pill buttons 3.75rem,
Montserrat (+ Vazirmatn for Persian), small uppercase section titles (letter-spacing 3.2px), red fixed header
with centered logo, white footer. Colors come from the theme (preset «طرح مرجع» = #E20019 / #C00015 / #FCF6E7 / #303030).

| Reference component | Section type key | Behaviour reproduced |
|---|---|---|
| `n3-key-visual-hp` | `key_visual` | aspect .786 / 16:9 / 2.4, videos play one after another with cross-fade, H1 with shadow, glass pill links with red dots, play/pause + music toggle (audio track) |
| `n3-banner-carousel` (initiatives) | `banner_carousel` | rounded banner, background per slide (desktop/mobile), stacked white cards active/middle/bottom/hide, arrow buttons, swipe |
| `n3-bento-5 type-a` (products) | `bento_grid` | 6-column bento layouts (5a, 5b, 4a, 3a, 2a), two alternating loop videos per card, white label pill + round arrow |
| `n3-carousel` + `n3-card-recipe` | `recipe_carousel` | square cards r=20px, hover blur overlay with red "View" pill, outlined tags (time/difficulty), dots (active = wide red), arrows |
| `n3-banner-single` (our actions / store) | `banner_single` | rounded banner, video or image background (desktop/mobile), white card r=30px with red title + primary button, start/end/auto |
| `n3-hp-ingredient` | `ingredients` | beige stage aspect 1.6, 4 floating PNGs with handwritten labels + sketch arrows, 2 blurred decor layers, scroll parallax |
| `n3-text-image` (heritage) | `text_image_n3` | text + rounded 785/500 media, side selectable |
| `story-list` + `n3-card-stories` | `story_carousel` | 328/495 cards, red panel slides up over the card on hover (desktop), white CTA pill |

The original Nutella texts/images/videos are loaded only by `python manage.py load_reference_demo`
(development only, removable with `--remove`; see README).

## Section map (original analysis)

| # | Reference block (`data-title` / class) | Behaviour in reference | Horsheed section type | Seeded admin name |
|---|---|---|---|---|
| 0 | `header.n3-header` + `nav.menu-main` | Sticky header, transparent over hero, mega-menu dropdowns, search, mobile drawer | `components/header.html` (Menu Builder + SiteSettings) | — |
| 1 | `section.n3-key-visual-hp` | Full-height **video key visual**, 8 product videos, category **tabs**, autoplay muted `playsinline`, `preload=metadata` only for the active video | `hero_slider` → Slider (display = **tabs**) | Hero ویدیویی تب‌دار |
| 2 | `initiatives` | Two large image cards with overlay title, text, "Discover more" | `feature_cards` (card_style = media, 2 columns) | دو کارت معرفی |
| 3 | `products` (`data-section-type=grid`) | Category tabs + grid mixing videos of ratios 16:9 / 9:16 / 4:5, lazy (`preload=none`) | `product_showcase` (tabs per category, asymmetric 12-col grid, optional category video) | ویترین محصولات |
| 4 | `recipes` (`recipe-list`) | Horizontal card carousel with meta | `product_carousel` (featured products) | کاروسل محصولات ویژه |
| 5 | `our-actions` | Full-width background video (separate mobile & 16:9 sources) + text + CTA | `background_video` (mobile media supported) | بخش ویدیوی تمام‌عرض |
| 6 | `inside-nutella` (ingredients) | Image + text + icon list | `image_text` with `items` (icon/image + label) | تصویر و متن با ویژگی‌ها |
| 7 | `inside-nutella` (heritage) | Text + image, reversed | `text_image` | متن و تصویر |
| 8 | `nutella-store` | Promotional banner + CTA | `custom_banner` (side/overlay/card layouts) | بنر همکاری |
| 9 | `stories` (`story-list`) | Story cards carousel | `latest_articles` (carousel layout) | آخرین مقالات |
| 10 | `footer.footer` | Link columns, socials, legal | `components/footer.html` (footer menu, socials, credit) | — |

## Interaction/technical patterns adopted

- Videos: `muted playsinline`, `disablepictureinpicture`, `aria-hidden`, real `src` assigned lazily
  (`data-src`) by IntersectionObserver; off-screen videos pause; per-slide mobile source.
- Hero tabs with progress indicator, autoplay/pause control (WCAG 2.2.2), keyboard + swipe.
- Scroll reveal (`data-animate`), disabled under `prefers-reduced-motion`.
- Transparent header over hero turning solid on scroll; hides on scroll down.

## Assets status

- Fonts: **not supplied** → font manager in dashboard; fallback stack until uploaded.
- Horsheed logo/images/videos: **not supplied** → branded gradient placeholders render until media is uploaded.
