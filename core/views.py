from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from competitions.models import Competition


def landing(request):
    if request.user.is_authenticated:
        return redirect("core:home")
    return render(request, "core/landing.html", {"debug": settings.DEBUG})


@login_required
def home(request):
    profile = getattr(request.user, "profile", None)
    display_name = (
        profile.nama_lengkap
        if profile
        else (request.user.get_full_name() or request.user.username)
    )
    competitions = Competition.objects.approved()
    return render(
        request,
        "core/home.html",
        {"competitions": competitions, "profile": profile, "display_name": display_name},
    )