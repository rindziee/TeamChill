from django.conf import settings
from django.contrib.auth import get_user_model, login


class DevAutoLoginMiddleware:
    """KHUSUS DEVELOPMENT. Kalau DEBUG=True dan DEV_AUTO_LOGIN=True, request apa pun
    (kecuali landing '/', halaman login, admin, static) otomatis login sebagai user 'dev'.
    Hapus middleware ini dari settings sebelum deploy."""

    EXEMPT_PATHS = ("/", "/accounts/login/")
    EXEMPT_PREFIXES = ("/admin/", "/static/", "/media/")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if (
            settings.DEBUG
            and getattr(settings, "DEV_AUTO_LOGIN", False)
            and not request.user.is_authenticated
            and request.path not in self.EXEMPT_PATHS
            and not request.path.startswith(self.EXEMPT_PREFIXES)
        ):
            User = get_user_model()
            user, created = User.objects.get_or_create(
                username="dev", defaults={"is_staff": True, "is_superuser": True}
            )
            if created:
                user.set_unusable_password()
                user.save()
            login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        return self.get_response(request)
