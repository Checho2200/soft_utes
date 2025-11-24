from django.conf import settings
from django.shortcuts import redirect, resolve_url
from django.urls import resolve, Resolver404


class LoginRequiredMiddleware:
    """Fuerza autenticación para todas las rutas no exentas."""

    def __init__(self, get_response):
        self.get_response = get_response
        login_url = resolve_url(getattr(settings, 'LOGIN_URL', 'login'))

        self.exempt_paths = {login_url.lstrip('/')}
        for url in getattr(settings, 'LOGIN_EXEMPT_URLS', []):
            self.exempt_paths.add(url.lstrip('/'))

        self.exempt_prefixes = [
            (getattr(settings, 'STATIC_URL', '/static/') or '/static/').lstrip('/'),
            (getattr(settings, 'MEDIA_URL', '/media/') or '/media/').lstrip('/'),
            'admin/',
            'orden-publica/',
        ]

        self.exempt_names = set(getattr(settings, 'LOGIN_EXEMPT_URLNAMES', []))

    def __call__(self, request):
        if request.user.is_authenticated:
            return self.get_response(request)

        path = (request.path_info or '/').lstrip('/')

        if self._is_exempt_path(path):
            return self.get_response(request)

        try:
            resolver = resolve(request.path_info)
        except Resolver404:
            return self.get_response(request)

        if resolver.view_name in self.exempt_names:
            return self.get_response(request)

        login_url = resolve_url(getattr(settings, 'LOGIN_URL', 'login'))
        return redirect(f"{login_url}?next={request.get_full_path()}")

    def _is_exempt_path(self, path: str) -> bool:
        if path in self.exempt_paths:
            return True

        for prefix in self.exempt_prefixes:
            if prefix and path.startswith(prefix):
                return True

        return False
