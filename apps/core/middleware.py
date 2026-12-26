from django.shortcuts import render

ALLOWED_DURING_MAINTENANCE = ("/dashboard/", "/accounts/", "/admin/", "/static/", "/media/", "/robots.txt", "/health/")


class SecurityHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=()")
        response.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        if request.path.startswith("/dashboard/"):
            response.setdefault("Cache-Control", "no-store")
            response.setdefault("X-Robots-Tag", "noindex, nofollow")
        return response


class MaintenanceModeMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not request.path.startswith(ALLOWED_DURING_MAINTENANCE):
            from apps.settings_manager.models import SiteSettings

            site = SiteSettings.load()
            if site.maintenance_mode and not (request.user.is_authenticated and request.user.is_staff):
                response = render(request, "frontend/errors/maintenance.html", {"message": site.maintenance_message}, status=503)
                response["Retry-After"] = "3600"
                return response
        return self.get_response(request)
