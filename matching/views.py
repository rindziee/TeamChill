import json

from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET, require_POST

from competitions.models import Competition

from . import services


def _active_competition(request):
    """?competition=<id> menang; ?competition=all = semua lomba;
    kalau tidak ada param, pakai pilihan lomba di session (home)."""
    if "competition" in request.GET:
        value = request.GET.get("competition")
        if value in ("", "all", "0"):
            return None
        return Competition.objects.approved().filter(pk=value).first()
    comp_id = request.session.get("active_competition_id")
    if not comp_id:
        return None
    return Competition.objects.approved().filter(pk=comp_id).first()


def _context(request, competition):
    return {
        "competitions": Competition.objects.approved(),
        "active": competition,
        "active_id": competition.pk if competition else None,
        "all_mode": competition is None,
        "cards": services.cards_for(request.user, competition),
        "matches": services.matches_for(request.user),
    }


@login_required
def swipe(request):
    competition = _active_competition(request)
    return render(request, "matching/swipe.html", _context(request, competition))


@login_required
@require_GET
def api_queue(request):
    competition = _active_competition(request)
    return JsonResponse({"cards": services.cards_for(request.user, competition)})


@login_required
@require_POST
def api_swipe(request):
    try:
        data = json.loads(request.body or b"{}")
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"error": "Request gak valid."}, status=400)
    if not isinstance(data, dict):
        return JsonResponse({"error": "Request gak valid."}, status=400)

    other = get_object_or_404(get_user_model(), pk=data.get("to_user"))
    liked = bool(data.get("liked"))

    competition = None
    comp_id = data.get("competition")
    if comp_id not in (None, "", 0, "0"):
        competition = Competition.objects.approved().filter(pk=comp_id).first()

    try:
        _, match, conv = services.record_swipe(request.user, other, competition, liked)
    except services.MatchError as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    payload = {"matched": match is not None}
    if match is not None:
        payload["match"] = {
            "name": services.display_name(other),
            "me": services.display_name(request.user),
            "competition": competition.name if competition else "",
            "room_id": conv.pk if conv else None,
        }
    return JsonResponse(payload)
