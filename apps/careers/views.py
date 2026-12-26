import os

from django.contrib import messages
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.audit.models import AuditLog, log
from apps.contacts.models import FormSettings
from apps.contacts.views import handle_form
from apps.core.seo import build_seo
from apps.dashboard.mixins import dashboard_view
from apps.settings_manager.models import SiteSettings

from .forms import ApplicationForm
from .models import CareerApplication, CareerPosition


def _enabled():
    if not SiteSettings.load().enable_careers:
        raise Http404


def position_list(request):
    _enabled()
    positions = CareerPosition.objects.live()
    form = ApplicationForm()
    return render(request, "frontend/careers/list.html", {"positions": positions, "form": form, "seo": build_seo(request, title="فرصت‌های شغلی", breadcrumbs=[("فرصت‌های شغلی", request.path)])})


def position_detail(request, slug):
    _enabled()
    position = get_object_or_404(CareerPosition.objects.live(), slug=slug)
    accepting = position.is_open and (not position.deadline or position.deadline >= timezone.localdate())
    form = ApplicationForm(request.POST or None, request.FILES or None)
    status = 200
    if request.method == "POST":
        if not accepting:
            raise Http404
        form.instance.position = position
        if form.is_valid():
            form.instance.resume_original_name = os.path.basename(form.cleaned_data["resume"].name)[:255]
        obj, status = handle_form(request, form, "career", FormSettings.load().application_success_message, "درخواست استخدام جدید", "dashboard:applications_edit")
        if status == 302:
            return redirect(position.get_absolute_url())
    seo = build_seo(request, position, title=position.title, description=position.summary, breadcrumbs=[("فرصت‌های شغلی", "/careers/"), (position.title, request.path)])
    return render(request, "frontend/careers/detail.html", {"position": position, "form": form, "accepting": accepting, "seo": seo}, status=status)


def general_apply(request):
    _enabled()
    form = ApplicationForm(request.POST or None, request.FILES or None)
    if request.method == "POST":
        if form.is_valid():
            form.instance.resume_original_name = os.path.basename(form.cleaned_data["resume"].name)[:255]
        obj, status = handle_form(request, form, "career", FormSettings.load().application_success_message, "درخواست استخدام جدید", "dashboard:applications_edit")
        if status == 302:
            return redirect("careers:list")
        messages.error(request, "لطفاً خطاهای فرم را بررسی کنید.")
    positions = CareerPosition.objects.live()
    return render(request, "frontend/careers/list.html", {"positions": positions, "form": form, "seo": build_seo(request, title="فرصت‌های شغلی")}, status=200 if request.method == "GET" else 400)


@dashboard_view("resume")
def download_resume(request, pk):
    """Private file served only to users holding careers.download_resume."""
    app = get_object_or_404(CareerApplication, pk=pk)
    if not app.resume:
        raise Http404
    log(request, AuditLog.Action.DOWNLOAD, app)
    response = FileResponse(app.resume.open("rb"), as_attachment=True, filename=app.resume_original_name or os.path.basename(app.resume.name))
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    return response
