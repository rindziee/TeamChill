from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .models import Competition


@login_required
@require_POST
def select(request):
    """Simpan pilihan 'mau cari tim buat lomba apa?' ke session. Kosong = semua lomba."""
    comp_id = request.POST.get("competition")
    if comp_id and Competition.objects.approved().filter(pk=comp_id).exists():
        request.session["active_competition_id"] = int(comp_id)
    else:
        request.session.pop("active_competition_id", None)

    nxt = request.POST.get("next", "")
    if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
        return redirect(nxt)
    return redirect("core:home")


# TODO(competitions): form usul lomba baru (is_approved=False), halaman detail lomba (opsional)
