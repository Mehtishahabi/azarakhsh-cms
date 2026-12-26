from django.conf import settings
from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme

from apps.core.ratelimit import client_ip, hit
from apps.core.seo import build_seo

from .forms import ContactForm, CooperationForm
from .models import FormSettings
from .notifications import notify_admins


def _rate_ok(request, name):
    return hit(f"form:{name}:{client_ip(request)}", settings.FORM_RATE_LIMIT, settings.FORM_RATE_WINDOW)


def handle_form(request, form, name, success_message, notify_title, dashboard_url):
    if not _rate_ok(request, name):
        messages.error(request, "تعداد ارسال‌های شما بیش از حد مجاز است. لطفاً چند دقیقه بعد دوباره تلاش کنید.")
        return None, 429
    if form.is_valid():
        obj = form.save(commit=False)
        obj.ip_address = client_ip(request)
        obj.save()
        notify_admins(obj, notify_title, dashboard_url)
        messages.success(request, success_message)
        return obj, 302
    if form.is_spam:
        # Pretend success to bots; nothing is stored.
        messages.success(request, success_message)
        return False, 302
    return None, 400


def contact(request):
    fs = FormSettings.load()
    if not fs.contact_enabled:
        raise Http404
    form = ContactForm(request.POST or None)
    status = 200
    if request.method == "POST":
        result, status = handle_form(request, form, "contact", fs.contact_success_message, "پیام تماس جدید", "dashboard:contacts_edit")
        if status == 302:
            return_to = request.POST.get("return_to", "")
            if url_has_allowed_host_and_scheme(return_to, allowed_hosts={request.get_host()}):
                return redirect(return_to)
            return redirect("contacts:contact")
    seo = build_seo(request, title="تماس با ما", description="راه‌های ارتباط با شرکت هورشید تابان انرژی پایدار")
    return render(request, "frontend/contact/contact.html", {"form": form, "seo": seo, "subjects": fs.subject_list(), "form_settings": fs}, status=status)


def cooperation(request):
    fs = FormSettings.load()
    if not fs.cooperation_enabled:
        raise Http404
    form = CooperationForm(request.POST or None)
    status = 200
    if request.method == "POST":
        result, status = handle_form(request, form, "cooperation", fs.cooperation_success_message, "درخواست همکاری جدید", "dashboard:cooperation_edit")
        if status == 302:
            return redirect("contacts:cooperation")
    seo = build_seo(request, title="همکاری با ما")
    return render(request, "frontend/contact/cooperation.html", {"form": form, "seo": seo, "form_settings": fs}, status=status)
