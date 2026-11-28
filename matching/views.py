from django.contrib.auth.decorators import login_required
from django.shortcuts import render


@login_required
def swipe(request):
    # `active_competition` sudah tersedia di template (None = semua lomba).
    # TODO(matching): ambil PartnerSearch aktif untuk lomba itu yang belum di-swipe,
    # endpoint like/skip (htmx/fetch)
    return render(request, "matching/swipe.html")
