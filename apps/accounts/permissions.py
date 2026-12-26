"""Module → action → Django permission map. Single source of truth for RBAC in the dashboard.

Actions: view, create, edit, delete, publish, unpublish, approve, export, manage.
"""

MODULES = {
    "pages": ("صفحات", "cms", "page", ["publish", "unpublish", "approve", "export"]),
    "projects": ("پروژه‌ها", "cms", "project", ["publish", "unpublish"]),
    "sliders": ("اسلایدرها", "sliders", "slider", []),
    "media": ("رسانه‌ها", "media_library", "mediaasset", []),
    "media_folders": ("دسته‌بندی رسانه‌ها", "media_library", "mediafolder", []),
    "products": ("محصولات", "products", "product", ["publish", "unpublish", "approve", "export"]),
    "product_categories": ("دسته‌بندی محصولات", "products", "productcategory", []),
    "articles": ("مقالات", "blog", "article", ["publish", "unpublish", "approve", "export"]),
    "article_categories": ("دسته‌بندی مقالات", "blog", "articlecategory", []),
    "article_tags": ("برچسب‌ها", "blog", "articletag", []),
    "contacts": ("پیام‌های تماس", "contacts", "contactsubmission", ["export"]),
    "cooperation": ("درخواست‌های همکاری", "contacts", "cooperationrequest", ["export"]),
    "careers": ("فرصت‌های شغلی", "careers", "careerposition", ["publish", "unpublish"]),
    "applications": ("درخواست‌های استخدام", "careers", "careerapplication", ["export"]),
    "menus": ("منوها", "navigation", "menu", []),
    "redirects": ("ریدایرکت‌ها", "seo", "redirectrule", []),
    "users": ("کاربران", "accounts", "user", []),
    "audit": ("گزارش فعالیت‌ها", "audit", "auditlog", []),
    "social": ("شبکه‌های اجتماعی", "settings_manager", "sociallink", []),
    "fonts": ("فونت‌ها", "settings_manager", "fontfamily", []),
}

# Settings-type permissions (action "manage")
SETTINGS_PERMS = {
    "general_settings": "settings_manager.manage_general_settings",
    "header_footer": "settings_manager.manage_header_footer",
    "theme": "settings_manager.manage_theme",
    "security_settings": "settings_manager.manage_security_settings",
    "developer_credit": "settings_manager.manage_developer_credit",
    "seo_settings": "seo.manage_seo",
    "forms": "contacts.manage_forms",
    "roles": "accounts.manage_roles",
    "security_reports": "accounts.view_security_reports",
    "media_settings": "media_library.manage_media_settings",
    "resume": "careers.download_resume",
    # Raw HTML/CSS/JS sections run unsanitized on public pages: grant only to trusted roles.
    "custom_code": "cms.custom_code_page",
}

ACTION_TO_DJANGO = {"view": "view", "create": "add", "edit": "change", "delete": "delete"}


def perm_for(module, action):
    if module in SETTINGS_PERMS:
        return SETTINGS_PERMS[module]
    label, app, model, extra = MODULES[module]
    if action in ACTION_TO_DJANGO:
        return f"{app}.{ACTION_TO_DJANGO[action]}_{model}"
    if action in extra:
        return f"{app}.{action}_{model}"
    raise KeyError(f"Unknown action {action} for {module}")


def can(user, module, action="view"):
    if not (user and user.is_authenticated and user.is_active):
        return False
    try:
        return user.has_perm(perm_for(module, action))
    except KeyError:
        return False


def module_actions(module):
    return ["view", "create", "edit", "delete"] + MODULES[module][3]


ALL = "__all__"
ROLE_DEFINITIONS = {
    "super_admin": ("Super Administrator", "دسترسی کامل به تمام بخش‌ها", ALL),
    "site_admin": ("Site Administrator", "مدیریت بخش‌های عمومی سایت بدون تنظیمات زیرساختی حساس", {
        **{m: ALL for m in MODULES if m not in ("users", "audit")},
        "audit": ["view"], "general_settings": ALL, "header_footer": ALL, "theme": ALL, "seo_settings": ALL, "forms": ALL, "media_settings": ALL, "resume": ALL, "custom_code": ALL,
    }),
    "content_manager": ("Content Manager", "مدیریت صفحات، مقالات، بنرها، اسلایدرها و رسانه‌ها", {
        "pages": ALL, "projects": ALL, "sliders": ALL, "media": ALL, "media_folders": ALL,
        "products": ALL, "product_categories": ALL, "articles": ALL, "article_categories": ALL, "article_tags": ALL, "menus": ALL,
    }),
    "editor": ("Editor", "ایجاد و ویرایش محتوا بدون مجوز انتشار", {
        "pages": ["view", "create", "edit"], "projects": ["view", "create", "edit"], "articles": ["view", "create", "edit"],
        "products": ["view", "create", "edit"], "article_categories": ["view"], "article_tags": ["view", "create"],
        "product_categories": ["view"], "media": ["view", "create"], "media_folders": ["view"], "sliders": ["view", "edit"],
    }),
    "seo_manager": ("SEO Manager", "مدیریت سئو صفحات و ریدایرکت‌ها", {
        "pages": ["view", "edit"], "articles": ["view", "edit"], "products": ["view", "edit"], "redirects": ALL, "seo_settings": ALL, "media": ["view"],
    }),
    "media_manager": ("Media Manager", "مدیریت تصاویر، ویدیوها و فایل‌ها", {"media": ALL, "media_folders": ALL, "sliders": ["view", "edit", "create"]}),
    "support_operator": ("Support Operator", "رسیدگی به پیام‌ها و فرم‌ها", {
        "contacts": ["view", "edit", "export"], "cooperation": ["view", "edit", "export"], "applications": ["view", "edit"], "resume": ALL,
    }),
    "viewer": ("Viewer", "فقط مشاهده", {m: ["view"] for m in ("pages", "projects", "articles", "products", "media", "sliders", "product_categories", "article_categories")}),
}


def permission_codenames_for(spec):
    """Expand a role spec into 'app.codename' strings."""
    perms = set()
    modules = {m: ALL for m in list(MODULES) + list(SETTINGS_PERMS)} if spec == ALL else spec
    for module, actions in modules.items():
        if module in SETTINGS_PERMS:
            perms.add(SETTINGS_PERMS[module])
            continue
        for action in (module_actions(module) if actions == ALL else actions):
            perms.add(perm_for(module, action))
    return perms
