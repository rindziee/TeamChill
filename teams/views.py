from django.contrib.auth.decorators import login_required
from django.shortcuts import render


@login_required
def team_list(request):
    # `active_competition` sudah tersedia di template (None = semua lomba).
    # TODO(teams): sub-tab "Semua tim" (yang masih open) & "Tim saya" (+ kelola join request)
    return render(request, "teams/team_list.html")
