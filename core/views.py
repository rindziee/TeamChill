from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from competitions.models import Competition


def landing(request):
    """Halaman '/'.
    - belum login -> landing page + tombol Masuk
    - sudah login -> Home (atau form profil kalau REQUIRE_PROFILE=True dan profil belum ada)
    """
    if request.user.is_authenticated:
        if settings.REQUIRE_PROFILE and not hasattr(request.user, "profile"):
            return redirect("accounts:profile_edit")
        return redirect("core:home")
    return render(request, "core/landing.html")


@login_required
def home(request):
    # TODO(core): tim saya, notif terbaru, lomba deadline dekat
    competitions = Competition.objects.approved()
    return render(request, "core/home.html", {"competitions": competitions})
