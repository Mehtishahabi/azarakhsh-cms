from django.conf import settings
from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.forms import AuthenticationForm
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST

from apps.audit.models import AuditLog, log
from apps.core.ratelimit import client_ip, hit, is_blocked, reset

from .middleware import SESSION_VERSION_KEY


class StyledAuthForm(AuthenticationForm):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        for f in self.fields.values():
            f.widget.attrs["class"] = "input"


class LoginView(auth_views.LoginView):
    template_name = "dashboard/registration/login.html"
    authentication_form = StyledAuthForm
    redirect_authenticated_user = True

    def keys(self):
        username = (self.request.POST.get("username") or "").lower()[:150]
        ip = client_ip(self.request)
        return f"login:ip:{ip}", f"login:user:{username}"

    def post(self, request, *args, **kwargs):
        ip_key, user_key = self.keys()
        limit = settings.LOGIN_MAX_ATTEMPTS
        if is_blocked(ip_key, limit * 4) or is_blocked(user_key, limit):
            messages.error(request, "به دلیل تلاش‌های ناموفق متعدد، ورود موقتاً مسدود شده است. لطفاً بعداً تلاش کنید.")
            return self.render_to_response(self.get_context_data(form=self.get_form()), status=429)
        return super().post(request, *args, **kwargs)

    def form_invalid(self, form):
        ip_key, user_key = self.keys()
        window = settings.LOGIN_LOCKOUT_SECONDS
        hit(ip_key, settings.LOGIN_MAX_ATTEMPTS * 4, window)
        hit(user_key, settings.LOGIN_MAX_ATTEMPTS, window)
        log(self.request, AuditLog.Action.LOGIN_FAILED, None, repr_text=f"نام کاربری: {self.request.POST.get('username', '')[:100]}")
        return super().form_invalid(form)

    def form_valid(self, form):
        response = super().form_valid(form)
        _ip, user_key = self.keys()
        reset(user_key)
        self.request.session[SESSION_VERSION_KEY] = self.request.user.session_version
        log(self.request, AuditLog.Action.LOGIN, self.request.user)
        return response


@require_POST
def logout_view(request):
    from django.contrib.auth import logout

    if request.user.is_authenticated:
        log(request, AuditLog.Action.LOGOUT, request.user)
    logout(request)
    return redirect("accounts:login")


class PasswordResetView(auth_views.PasswordResetView):
    template_name = "dashboard/registration/password_reset.html"
    email_template_name = "dashboard/registration/password_reset_email.txt"
    subject_template_name = "dashboard/registration/password_reset_subject.txt"
    success_url = reverse_lazy("accounts:password_reset_done")

    def post(self, request, *args, **kwargs):
        if not hit(f"pwreset:{client_ip(request)}", 5, 3600):
            messages.error(request, "تعداد درخواست‌ها بیش از حد مجاز است.")
            return redirect("accounts:password_reset")
        return super().post(request, *args, **kwargs)

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["email"].widget.attrs["class"] = "input"
        return form


class PasswordResetConfirmView(auth_views.PasswordResetConfirmView):
    template_name = "dashboard/registration/password_reset_confirm.html"
    success_url = reverse_lazy("accounts:password_reset_complete")

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        for f in form.fields.values():
            f.widget.attrs["class"] = "input"
        return form

    def form_valid(self, form):
        response = super().form_valid(form)
        form.user.invalidate_sessions()
        return response
