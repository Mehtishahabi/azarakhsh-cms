"""Generic, permission-enforced CRUD for dashboard modules (list/search/filter/create/edit/delete/workflow/export)."""
import csv

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import models
from django.db.models import ProtectedError, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path, reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.accounts.permissions import MODULES, can
from apps.audit.models import AuditLog, diff, log
from apps.core.context_processors import clear_public_caches

from .mixins import dashboard_view
from .workflow import allowed_transitions, apply_transition, can_edit_object


class Column:
    def __init__(self, label, attr, kind="text", link=False):
        self.label, self.attr, self.kind, self.link = label, attr, kind, link

    def value(self, obj):
        v = obj
        for part in self.attr.split("."):
            v = getattr(v, part, None) if v is not None else None
            if callable(v) and not isinstance(v, models.Manager):
                v = v()
        return v


class Crud:
    module = None
    model = None
    form_class = None
    name = None  # url namespace prefix e.g. "products"
    title = ""
    title_singular = ""
    columns = []
    search_fields = []
    filters = []  # (param, label, choices, lookup)
    select_related = []
    ordering = None
    paginate_by = 25
    list_template = "dashboard/crud/list.html"
    form_template = "dashboard/crud/form.html"
    export_fields = []
    form_tabs = None  # [(title, [fields])]
    allow_create = True

    @property
    def extra_actions(self):
        return MODULES[self.module][3]

    @property
    def publishable(self):
        return any(f.name == "status" for f in self.model._meta.fields)

    # ------------------------------------------------------------ helpers
    def url(self, action, *args):
        return reverse(f"dashboard:{self.name}_{action}", args=args)

    def get_queryset(self, request):
        qs = self.model._default_manager.all()
        if self.select_related:
            qs = qs.select_related(*self.select_related)
        if self.ordering:
            qs = qs.order_by(*self.ordering)
        q = request.GET.get("q", "").strip()
        if q and self.search_fields:
            cond = Q()
            for f in self.search_fields:
                cond |= Q(**{f"{f}__icontains": q})
            qs = qs.filter(cond)
        for param, _label, choices, lookup in self.get_filters():
            val = request.GET.get(param)
            if val not in (None, "") and val in {str(c[0]) for c in choices}:
                qs = qs.filter(**{lookup: val})
        return qs

    def get_filters(self):
        filters = list(self.filters)
        if self.publishable and not any(f[0] == "status" for f in filters):
            from apps.core.models import Status

            filters.insert(0, ("status", "وضعیت", Status.choices, "status"))
        return filters

    def get_form_kwargs(self, request, obj):
        return {}

    def before_save(self, request, obj, form, created):
        if hasattr(obj, "updated_by_id"):
            obj.updated_by = request.user
            if created:
                obj.created_by = request.user

    def after_save(self, request, obj, form, created):
        pass

    def extra_context(self, request, obj=None):
        return {}

    def tracked_fields(self, form):
        return [f for f in form.fields if f in {x.name for x in self.model._meta.fields}]

    # ------------------------------------------------------------ views
    def list_view(self, request):
        qs = self.get_queryset(request)
        page = Paginator(qs, self.paginate_by).get_page(request.GET.get("page"))
        params = request.GET.copy()
        params.pop("page", None)
        rows = [(obj, [(c, c.value(obj)) for c in self.columns]) for obj in page.object_list]
        return render(request, self.list_template, {
            "crud": self, "page_obj": page, "rows": rows, "filters": self.get_filters(), "query": params.urlencode(),
            "can_create": self.allow_create and can(request.user, self.module, "create"),
            "can_edit": can(request.user, self.module, "edit"), "can_delete": can(request.user, self.module, "delete"),
            "can_export": "export" in self.extra_actions and can(request.user, self.module, "export"),
            **self.extra_context(request),
        })

    def form_view(self, request, pk=None):
        obj = get_object_or_404(self.model, pk=pk) if pk else None
        if obj is None and not (self.allow_create and can(request.user, self.module, "create")):
            raise PermissionDenied
        editable = obj is None or can_edit_object(request.user, self.module, obj, self.extra_actions)
        if request.method == "POST" and not editable:
            raise PermissionDenied
        kwargs = self.get_form_kwargs(request, obj)
        form = self.form_class(request.POST or None, request.FILES or None, instance=obj, **kwargs)
        if self.publishable and "publish_at" in form.fields and not can(request.user, self.module, "publish"):
            del form.fields["publish_at"]  # scheduling is a publishing right
        if not editable:
            for f in form.fields.values():
                f.disabled = True
        if request.method == "POST" and form.is_valid():
            created = obj is None
            before = {f: getattr(obj, f + "_id", None) if f + "_id" in obj.__dict__ else getattr(obj, f, None) for f in self.tracked_fields(form)} if obj else {}
            instance = form.save(commit=False)
            self.before_save(request, instance, form, created)
            instance.save()
            form.save_m2m()
            self.after_save(request, instance, form, created)
            clear_public_caches()
            log(request, AuditLog.Action.CREATE if created else AuditLog.Action.UPDATE, instance,
                {} if created else diff(before, instance, self.tracked_fields(form)))
            messages.success(request, f"«{instance}» ذخیره شد.")
            if "save_continue" in request.POST or created:
                return redirect(self.url("edit", instance.pk))
            return redirect(self.url("list"))
        if request.method == "POST":
            messages.error(request, "لطفاً خطاهای فرم را بررسی کنید.")
        transitions = allowed_transitions(request.user, self.module, obj, self.extra_actions) if obj and self.publishable else []
        return render(request, self.form_template, {
            "crud": self, "form": form, "object": obj, "editable": editable, "transitions": transitions,
            "tabs": self.build_tabs(form), "can_delete": obj and can(request.user, self.module, "delete"),
            **self.extra_context(request, obj),
        })

    def build_tabs(self, form):
        if not self.form_tabs:
            seo = [f for f in form.fields if f in {"seo_title", "meta_description", "meta_robots", "canonical_url", "og_title", "og_description", "og_image", "twitter_card", "focus_keyword", "include_in_sitemap"}]
            main = [f for f in form.fields if f not in seo]
            tabs = [("اطلاعات اصلی", main)]
            if seo:
                tabs.append(("سئو", seo))
            return [(t, [form[f] for f in fs], t == "سئو") for t, fs in tabs]
        return [(t, [form[f] for f in fs if f in form.fields], t == "سئو") for t, fs in self.form_tabs]

    def delete_view(self, request, pk):
        obj = get_object_or_404(self.model, pk=pk)
        text = str(obj)
        try:
            self.perform_delete(request, obj)
        except ProtectedError:
            messages.error(request, "این مورد در جای دیگری استفاده شده و قابل حذف نیست.")
            return redirect(self.url("list"))
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
            return redirect(self.url("list"))
        log(request, AuditLog.Action.DELETE, None, repr_text=f"{self.title_singular}: {text}")
        clear_public_caches()
        messages.success(request, f"«{text}» حذف شد.")
        return redirect(self.url("list"))

    def perform_delete(self, request, obj):
        obj.delete()

    def transition_view(self, request, pk, action):
        obj = get_object_or_404(self.model, pk=pk)
        try:
            label = apply_transition(request, self.module, obj, action, self.extra_actions)
            clear_public_caches()
            messages.success(request, f"{label} انجام شد.")
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
        from .mixins import safe_next

        return safe_next(request, self.url("edit", obj.pk))

    def export_view(self, request):
        qs = self.get_queryset(request)
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="{self.name}-{timezone.now():%Y%m%d}.csv"'
        response.write("﻿")
        writer = csv.writer(response)
        fields = self.export_fields or [f.name for f in self.model._meta.fields]
        writer.writerow([str(self.model._meta.get_field(f).verbose_name) for f in fields])
        for obj in qs.iterator():
            row = []
            for f in fields:
                v = getattr(obj, f"get_{f}_display", lambda f=f: getattr(obj, f))()
                v = "" if v is None else str(v)
                if v[:1] in ("=", "+", "-", "@"):
                    v = "'" + v  # CSV formula-injection guard
                row.append(v)
            writer.writerow(row)
        log(request, AuditLog.Action.EXPORT, None, repr_text=f"خروجی {self.title} ({qs.count()} ردیف)")
        return response

    # ------------------------------------------------------------ urls
    def urls(self):
        m = self.module
        n = self.name
        patterns = [
            path(f"{n}/", dashboard_view(m, "view")(self.list_view), name=f"{n}_list"),
            path(f"{n}/new/", dashboard_view(m, "view")(self.form_view), name=f"{n}_create"),
            path(f"{n}/<int:pk>/", dashboard_view(m, "view")(self.form_view), name=f"{n}_edit"),
            path(f"{n}/<int:pk>/delete/", require_POST(dashboard_view(m, "delete")(self.delete_view)), name=f"{n}_delete"),
        ]
        if self.publishable:
            patterns.append(path(f"{n}/<int:pk>/status/<slug:action>/", require_POST(dashboard_view(m, "view")(self.transition_view)), name=f"{n}_transition"))
        if "export" in self.extra_actions:
            patterns.append(path(f"{n}/export/", dashboard_view(m, "export")(self.export_view), name=f"{n}_export"))
        return patterns
