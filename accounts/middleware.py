from django.conf import settings
from django.shortcuts import redirect


class ProfileRequiredMiddleware:
    """Kalau settings.REQUIRE_PROFILE = True: user login tanpa profil dipaksa ke form profil."""

    EXEMPT_PREFIXES = ("/accounts/", "/admin/", "/static/", "/media/")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user
        if (
            settings.REQUIRE_PROFILE
            and user.is_authenticated
            and not hasattr(user, "profile")
            and request.path != "/"
            and not request.path.startswith(self.EXEMPT_PREFIXES)
        ):
            return redirect("accounts:profile_edit")
        return self.get_response(request)
