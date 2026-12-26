from functools import wraps

from django.contrib.auth.mixins import AccessMixin
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect

from apps.accounts.permissions import can


def dashboard_user(user):
    return user.is_authenticated and user.is_active and user.is_staff


def require(request, module, action="view"):
    """Backend permission check; raises 403 regardless of what the UI shows."""
    if not can(request.user, module, action):
        raise PermissionDenied


class DashboardMixin(AccessMixin):
    module = None
    action = "view"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not dashboard_user(request.user):
            raise PermissionDenied
        if self.module:
            require(request, self.module, self.get_required_action())
        return super().dispatch(request, *args, **kwargs)

    def get_required_action(self):
        return self.action


def dashboard_view(module=None, action="view"):
    def deco(fn):
        @wraps(fn)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                from django.contrib.auth.views import redirect_to_login

                return redirect_to_login(request.get_full_path())
            if not dashboard_user(request.user):
                raise PermissionDenied
            if module:
                require(request, module, action)
            return fn(request, *args, **kwargs)

        return wrapper

    return deco


def safe_next(request, fallback):
    from django.utils.http import url_has_allowed_host_and_scheme

    nxt = request.POST.get("next") or request.GET.get("next")
    if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return redirect(nxt)
    return redirect(fallback)
