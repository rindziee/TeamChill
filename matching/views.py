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


def _focus_id(request):
    """?focus=<user id>: kartu orang itu ditaruh paling depan (tombol INSPECT di Home)."""
    value = request.GET.get("focus", "")
    return int(value) if value.isdigit() else None


def _context(request, competition, focus_id=None):
    return {
        "competitions": Competition.objects.approved(),
        "active": competition,
        "active_id": competition.pk if competition else None,
        "all_mode": competition is None,
        "cards": services.cards_for(request.user, competition, focus_id),
        "matches": services.matches_for(request.user),
    }


@login_required
def swipe(request):
    competition = _active_competition(request)
    return render(request, "matching/swipe.html", _context(request, competition, _focus_id(request)))


@login_required
@require_GET
def api_queue(request):
    competition = _active_competition(request)
    return JsonResponse({"cards": services.cards_for(request.user, competition, _focus_id(request))})


@login_required
@require_POST
def api_swipe(request):
    try:
        data = json.loads(request.body or b"{}")
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"error": "Request gak valid."}, status=400)
    if not isinstance(data, dict):
        return JsonResponse({"error": "Request gak valid."}, status=400)

    to_user = data.get("to_user")
    if not str(to_user).isdigit():
        return JsonResponse({"error": "Request gak valid."}, status=400)
    other = get_object_or_404(get_user_model(), pk=to_user)
    liked = bool(data.get("liked"))

    competition = None
    comp_id = data.get("competition")
    if str(comp_id).isdigit() and int(comp_id) > 0:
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
            "chat_url": services.room_url(conv.pk) if conv else None,
        }
    return JsonResponse(payload)
