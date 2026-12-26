from django.contrib.auth import logout

SESSION_VERSION_KEY = "_session_version"


class ActiveSessionMiddleware:
    """Logs out sessions of deactivated users or sessions invalidated by an administrator."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            stored = request.session.get(SESSION_VERSION_KEY)
            if stored is None:
                request.session[SESSION_VERSION_KEY] = user.session_version
            elif stored != user.session_version or not user.is_active:
                logout(request)
        return self.get_response(request)
