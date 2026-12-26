from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.models import Role
from apps.accounts.permissions import can
from apps.audit.models import AuditLog, log

from ..forms import SETTINGS_LABELS, RoleForm, UserForm, permission_matrix
from ..mixins import dashboard_view

User = get_user_model()


def _guard_superuser_target(request, user):
    if user.is_superuser and not request.user.is_superuser:
        raise PermissionDenied


@dashboard_view("users", "view")
def user_list(request):
    qs = User.objects.prefetch_related("groups").order_by("-date_joined")
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(username__icontains=q) | Q(first_name__icontains=q) | Q(last_name__icontains=q) | Q(email__icontains=q))
    if request.GET.get("active") in ("0", "1"):
        qs = qs.filter(is_active=request.GET["active"] == "1")
    page = Paginator(qs, 25).get_page(request.GET.get("page"))
    return render(request, "dashboard/users/list.html", {"page_obj": page, "can_create": can(request.user, "users", "create"), "can_edit": can(request.user, "users", "edit")})


@dashboard_view("users", "view")
def user_form(request, pk=None):
    user = get_object_or_404(User, pk=pk) if pk else None
    if request.method == "POST":
        if not can(request.user, "users", "edit" if pk else "create"):
            raise PermissionDenied
        if user:
            _guard_superuser_target(request, user)
    form = UserForm(request.POST or None, instance=user, request_user=request.user)
    if request.method == "POST" and form.is_valid():
        before = set(user.groups.values_list("name", flat=True)) if user else set()
        obj = form.save()
        after = set(obj.groups.values_list("name", flat=True))
        log(request, AuditLog.Action.CREATE if not pk else AuditLog.Action.UPDATE, obj)
        if before != after:
            log(request, AuditLog.Action.PERMISSION, obj, {"roles": {"from": sorted(before), "to": sorted(after)}})
        if not obj.is_active:
            obj.invalidate_sessions()
        messages.success(request, "کاربر ذخیره شد.")
        return redirect("dashboard:users_edit", pk=obj.pk)
    return render(request, "dashboard/users/form.html", {"form": form, "object": user, "can_edit": can(request.user, "users", "edit" if pk else "create")})


@require_POST
@dashboard_view("users", "edit")
def user_action(request, pk, action):
    user = get_object_or_404(User, pk=pk)
    _guard_superuser_target(request, user)
    if user.pk == request.user.pk and action in ("deactivate", "delete"):
        messages.error(request, "این عملیات روی حساب خودتان مجاز نیست.")
        return redirect("dashboard:users_edit", pk=pk)
    if action == "logout_all":
        user.invalidate_sessions()
        log(request, AuditLog.Action.UPDATE, user, {"sessions": "invalidated"})
        messages.success(request, "تمام نشست‌های فعال کاربر باطل شد.")
    elif action in ("activate", "deactivate"):
        user.is_active = action == "activate"
        user.save(update_fields=["is_active"])
        if not user.is_active:
            user.invalidate_sessions()
        log(request, AuditLog.Action.UPDATE, user, {"is_active": user.is_active})
        messages.success(request, "وضعیت حساب تغییر کرد.")
    elif action == "delete":
        if not can(request.user, "users", "delete"):
            raise PermissionDenied
        log(request, AuditLog.Action.DELETE, user)
        user.delete()
        messages.success(request, "کاربر حذف شد.")
        return redirect("dashboard:users_list")
    return redirect("dashboard:users_edit", pk=pk)


@dashboard_view("roles")
def role_list(request):
    roles = Role.objects.select_related("group").prefetch_related("group__permissions", "group__user_set")
    return render(request, "dashboard/users/roles.html", {"roles": roles})


@dashboard_view("roles")
def role_form(request, pk=None):
    role = get_object_or_404(Role, pk=pk) if pk else None
    if role and role.group.name == "Super Administrator" and not request.user.is_superuser:
        raise PermissionDenied
    form = RoleForm(request.POST or None, role=role, request_user=request.user)
    if request.method == "POST" and form.is_valid():
        perms = form.chosen_permissions()
        if role:
            before = sorted(role.group.permissions.values_list("codename", flat=True))
            role.title = form.cleaned_data["title"]
            role.description = form.cleaned_data["description"]
            role.group.name = role.title
            role.group.save()
            role.save()
        else:
            group = Group.objects.create(name=form.cleaned_data["title"])
            role = Role.objects.create(group=group, title=group.name, description=form.cleaned_data["description"])
            before = []
        role.group.permissions.set(perms)
        log(request, AuditLog.Action.PERMISSION, role, {"permissions": {"from": before, "to": sorted(p.codename for p in perms)}})
        messages.success(request, "نقش و مجوزها ذخیره شد.")
        return redirect("dashboard:role_edit", pk=role.pk)
    return render(request, "dashboard/users/role_form.html", {"form": form, "role": role, "matrix": permission_matrix(), "selected": form.selected,
                                                              "settings_perms": SETTINGS_LABELS})


@require_POST
@dashboard_view("roles")
def role_delete(request, pk):
    role = get_object_or_404(Role, pk=pk)
    if role.is_system:
        messages.error(request, "نقش‌های سیستمی قابل حذف نیستند.")
        return redirect("dashboard:role_edit", pk=pk)
    log(request, AuditLog.Action.DELETE, role)
    role.group.delete()
    messages.success(request, "نقش حذف شد.")
    return redirect("dashboard:roles")
