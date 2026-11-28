from .models import Competition


def active_competition(request):
    """Lomba yang lagi dipilih user (disimpan di session). Tersedia di semua template
    sebagai `active_competition` (None = semua lomba)."""
    session = getattr(request, "session", None)
    comp_id = session.get("active_competition_id") if session is not None else None
    comp = Competition.objects.approved().filter(pk=comp_id).first() if comp_id else None
    return {"active_competition": comp}
