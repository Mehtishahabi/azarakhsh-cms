"""Overview, reports, activity log, profile."""
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.forms import PasswordChangeForm
from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDate
from django.shortcuts import redirect, render
from django.utils import timezone

from apps.accounts.permissions import can
from apps.audit.models import AuditLog
from apps.blog.models import Article
from apps.careers.models import CareerApplication
from apps.cms.models import Page
from apps.contacts.models import ContactSubmission, CooperationRequest
from apps.core.models import Status
from apps.media_library.models import MediaAsset
from apps.products.models import Product

from ..forms import ProfileForm
from ..mixins import dashboard_view


def daily_series(qs, field, days=30):
    start = timezone.localdate() - timedelta(days=days - 1)
    rows = qs.filter(**{f"{field}__date__gte": start}).annotate(d=TruncDate(field)).values("d").annotate(c=Count("id"))
    counts = {r["d"]: r["c"] for r in rows}
    return [{"date": start + timedelta(days=i), "count": counts.get(start + timedelta(days=i), 0)} for i in range(days)]


def with_heights(series, key="count"):
    peak = max([p[key] for p in series] + [1])
    for p in series:
        p["pct"] = round(p[key] * 100 / peak)
    return series


@dashboard_view()
def index(request):
    u = request.user
    ctx = {"cards": [], "alerts": []}
    from apps.core.models import DemoObject

    if DemoObject.objects.exists():
        ctx["alerts"].append("محتوای نمایشی مرجع (تصاویر، ویدیوها و نشان تجاری Nutella/Ferrero) بارگذاری شده است. این محتوا فقط برای توسعه است؛ "
                             "پیش از انتشار عمومی آن را با محتوای هورشید جایگزین یا با دستور «python manage.py load_reference_demo --remove» حذف کنید.")
    if can(u, "pages"):
        ctx["cards"] += [("کل صفحات", Page.objects.count(), "dashboard:pages_list"), ("صفحات منتشرشده", Page.objects.live().count(), "dashboard:pages_list")]
    if can(u, "articles"):
        ctx["cards"].append(("مقالات", Article.objects.count(), "dashboard:articles_list"))
    if can(u, "products"):
        ctx["cards"].append(("محصولات", Product.objects.count(), "dashboard:products_list"))
    if can(u, "users"):
        from django.contrib.auth import get_user_model

        ctx["cards"].append(("کاربران", get_user_model().objects.count(), "dashboard:users_list"))
    if can(u, "contacts"):
        unread = ContactSubmission.objects.filter(is_read=False).count()
        ctx["cards"] += [("پیام‌های تماس", ContactSubmission.objects.count(), "dashboard:contacts_list"), ("پیام‌های خوانده‌نشده", unread, "dashboard:contacts_list")]
        ctx["messages_chart"] = with_heights(daily_series(ContactSubmission.objects.all(), "created_at"))
        ctx["latest_submissions"] = ContactSubmission.objects.order_by("-created_at")[:6]
        if unread:
            ctx["alerts"].append(f"{unread} پیام تماس خوانده‌نشده دارید.")
    if can(u, "media"):
        ctx["cards"].append(("رسانه‌ها", MediaAsset.objects.count(), "dashboard:media_library"))
    if can(u, "articles") or can(u, "pages"):
        published = list(Article.objects.filter(published_at__isnull=False).values_list("published_at", flat=True)) + list(Page.objects.filter(published_at__isnull=False).values_list("published_at", flat=True))
        start = timezone.localdate() - timedelta(days=29)
        series = [{"date": start + timedelta(days=i), "count": 0} for i in range(30)]
        for dt in published:
            d = timezone.localtime(dt).date()
            if d >= start:
                series[(d - start).days]["count"] += 1
        ctx["published_chart"] = with_heights(series)
        pending = list(Page.objects.filter(status__in=[Status.PENDING, Status.APPROVED]).order_by("-updated_at")[:5]) + list(Article.objects.filter(status__in=[Status.PENDING, Status.APPROVED]).order_by("-updated_at")[:5])
        ctx["pending"] = pending
        ctx["scheduled"] = list(Article.objects.filter(status=Status.PUBLISHED, publish_at__gt=timezone.now())[:5])
        changed = Page.objects.filter(status=Status.PUBLISHED, has_unpublished_changes=True).count()
        if changed:
            ctx["alerts"].append(f"{changed} صفحه منتشرشده دارای تغییرات منتشرنشده است.")
    if can(u, "audit"):
        ctx["activity"] = AuditLog.objects.select_related("user")[:10]
    if can(u, "applications"):
        n = CareerApplication.objects.filter(is_read=False).count()
        if n:
            ctx["alerts"].append(f"{n} درخواست استخدام بررسی‌نشده.")
    if can(u, "cooperation"):
        n = CooperationRequest.objects.filter(is_read=False).count()
        if n:
            ctx["alerts"].append(f"{n} درخواست همکاری بررسی‌نشده.")
    from apps.analytics.models import DailyPageView

    if can(u, "pages"):
        start = timezone.localdate() - timedelta(days=29)
        rows = DailyPageView.objects.filter(date__gte=start).values("date").annotate(c=Sum("views"))
        counts = {r["date"]: r["c"] for r in rows}
        ctx["views_chart"] = with_heights([{"date": start + timedelta(days=i), "count": counts.get(start + timedelta(days=i), 0)} for i in range(30)])
        ctx["views_total"] = sum(counts.values())
    return render(request, "dashboard/index.html", ctx)


@dashboard_view("pages", "view")
def reports(request):
    from apps.analytics.models import DailyPageView

    days = int(request.GET.get("days", 30)) if request.GET.get("days", "30") in ("7", "30", "90") else 30
    start = timezone.localdate() - timedelta(days=days - 1)
    qs = DailyPageView.objects.filter(date__gte=start)
    top = qs.values("path").annotate(v=Sum("views")).order_by("-v")[:20]
    series = {r["date"]: r["c"] for r in qs.values("date").annotate(c=Sum("views"))}
    chart = with_heights([{"date": start + timedelta(days=i), "count": series.get(start + timedelta(days=i), 0)} for i in range(days)])
    top_articles = qs.filter(path__startswith="/blog/").exclude(path="/blog/").values("path").annotate(v=Sum("views")).order_by("-v")[:10]
    top_products = qs.filter(path__startswith="/products/").exclude(path="/products/").values("path").annotate(v=Sum("views")).order_by("-v")[:10]
    forms_count = {
        "contacts": ContactSubmission.objects.filter(created_at__date__gte=start).count(),
        "cooperation": CooperationRequest.objects.filter(created_at__date__gte=start).count(),
        "applications": CareerApplication.objects.filter(created_at__date__gte=start).count(),
    }
    return render(request, "dashboard/reports.html", {"days": days, "top": top, "chart": chart, "total": sum(series.values()),
                                                      "top_articles": top_articles, "top_products": top_products, "forms_count": forms_count})


@dashboard_view("audit", "view")
def activity(request):
    qs = AuditLog.objects.select_related("user")
    action = request.GET.get("action")
    if action in dict(AuditLog.Action.choices):
        qs = qs.filter(action=action)
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(username__icontains=q) | Q(object_repr__icontains=q) | Q(model_label__icontains=q))
    if not can(request.user, "security_reports"):
        qs = qs.exclude(action__in=[AuditLog.Action.LOGIN_FAILED, AuditLog.Action.LOGIN, AuditLog.Action.LOGOUT])
    page = Paginator(qs, 40).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return render(request, "dashboard/activity.html", {"page_obj": page, "actions": AuditLog.Action.choices, "query": params.urlencode()})


@dashboard_view()
def profile(request):
    form = ProfileForm(request.POST or None, instance=request.user, prefix="p")
    pw = PasswordChangeForm(request.user, request.POST or None, prefix="pw")
    for f in pw.fields.values():
        f.widget.attrs["class"] = "input"
    if request.method == "POST":
        if "profile" in request.POST and form.is_valid():
            form.save()
            messages.success(request, "پروفایل ذخیره شد.")
            return redirect("dashboard:profile")
        if "password" in request.POST and pw.is_valid():
            user = pw.save()
            user.invalidate_sessions()  # sign out every other device
            update_session_auth_hash(request, user)
            from apps.accounts.middleware import SESSION_VERSION_KEY

            request.session[SESSION_VERSION_KEY] = user.session_version
            messages.success(request, "رمز عبور تغییر کرد و سایر نشست‌ها خارج شدند.")
            return redirect("dashboard:profile")
    return render(request, "dashboard/profile.html", {"form": form, "pw_form": pw})
