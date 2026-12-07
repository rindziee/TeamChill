from django.shortcuts import redirect

from .models import Profile

ALLOWED = {"accounts:profile_edit", "accounts:login", "accounts:logout"}


class ProfileRequiredMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        user = request.user
        if not user.is_authenticated or user.is_superuser:
            return None
        match = request.resolver_match
        if match.app_name == "admin" or match.view_name in ALLOWED:
            return None
        if not Profile.objects.filter(user=user).exists():
            return redirect("accounts:profile_edit")
        return None