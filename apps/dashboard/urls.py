from django.urls import path

from .modules import CRUDS
from .views import builder, core, media, settings, structure, users

app_name = "dashboard"

urlpatterns = [
    path("", core.index, name="index"),
    path("reports/", core.reports, name="reports"),
    path("activity/", core.activity, name="activity"),
    path("profile/", core.profile, name="profile"),
    # page builder
    path("pages/<int:pk>/builder/", builder.builder, name="page_builder"),
    path("pages/<int:pk>/sections/add/", builder.section_add, name="section_add"),
    path("pages/<int:pk>/sections/reorder/", builder.section_reorder, name="section_reorder"),
    path("pages/<int:pk>/sections/<int:sid>/", builder.section_edit, name="section_edit"),
    path("pages/<int:pk>/sections/<int:sid>/preview/", builder.section_live_preview, name="section_live_preview"),
    path("pages/<int:pk>/sections/<int:sid>/<slug:action>/", builder.section_action, name="section_action"),
    path("pages/<int:pk>/preview/", builder.page_preview, name="page_preview"),
    path("pages/<int:pk>/preview/devices/", builder.page_preview_frame, name="page_preview_frame"),
    path("pages/<int:pk>/revisions/<int:rid>/", builder.revision_detail, name="revision_detail"),
    path("pages/<int:pk>/revisions/<int:rid>/restore/", builder.revision_restore, name="revision_restore"),
    # media
    path("media/", media.library, name="media_library"),
    path("media/upload/", media.upload, name="media_upload"),
    path("media/picker/", media.picker, name="media_picker"),
    path("media/<int:pk>/", media.detail, name="media_detail"),
    path("media/<int:pk>/delete/", media.delete, name="media_delete"),
    # sliders / menus / products children
    path("sliders/<int:slider_pk>/slides/new/", structure.slide_form, name="slide_create"),
    path("sliders/<int:slider_pk>/slides/<int:pk>/", structure.slide_form, name="slide_edit"),
    path("sliders/<int:slider_pk>/slides/<int:pk>/delete/", structure.slide_delete, name="slide_delete"),
    path("sliders/<int:slider_pk>/slides/reorder/", structure.slide_reorder, name="slide_reorder"),
    path("menus/<int:menu_pk>/items/new/", structure.menu_item_form, name="menu_item_create"),
    path("menus/<int:menu_pk>/items/<int:pk>/", structure.menu_item_form, name="menu_item_edit"),
    path("menus/<int:menu_pk>/items/<int:pk>/delete/", structure.menu_item_delete, name="menu_item_delete"),
    path("menus/<int:menu_pk>/items/reorder/", structure.menu_reorder, name="menu_reorder"),
    path("products/<int:pk>/children/", structure.product_children, name="product_children"),
    # settings
    path("settings/site/<slug:section>/", settings.site_settings, name="site_settings"),
    path("settings/theme/", settings.theme, name="theme"),
    path("settings/theme/activate/", settings.theme_activate, name="theme_activate"),
    path("settings/theme/preview/<slug:key>/", settings.theme_preview_frame, name="theme_preview"),
    path("settings/theme/preview/<slug:key>/render/", settings.theme_preview_render, name="theme_preview_render"),
    path("settings/fonts/", settings.fonts, name="fonts"),
    path("settings/fonts/<int:pk>/", settings.font_detail, name="font_detail"),
    path("settings/fonts/<int:pk>/files/<int:file_pk>/delete/", settings.font_file_delete, name="font_file_delete"),
    path("settings/seo/", settings.seo_settings, name="seo_settings"),
    path("settings/forms/", settings.form_settings, name="form_settings"),
    path("settings/security/", settings.security_overview, name="security_overview"),
    # users & roles
    path("users/", users.user_list, name="users_list"),
    path("users/new/", users.user_form, name="users_create"),
    path("users/<int:pk>/", users.user_form, name="users_edit"),
    path("users/<int:pk>/<slug:action>/", users.user_action, name="users_action"),
    path("roles/", users.role_list, name="roles"),
    path("roles/new/", users.role_form, name="role_create"),
    path("roles/<int:pk>/", users.role_form, name="role_edit"),
    path("roles/<int:pk>/delete/", users.role_delete, name="role_delete"),
]

for crud in CRUDS:
    urlpatterns += crud.urls()
