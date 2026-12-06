"""View chat. Halaman inbox (HTML) + API JSON kecil yang dipanggil JS lewat polling.

Semua endpoint API:
  - balas 401 JSON (bukan redirect) kalau belum login
  - cek user ∈ ruang di SETIAP request (ruang orang lain = 404, jadi gak bocor ada/enggaknya)
"""
import json
from functools import wraps

from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET, require_POST

from . import serializers, services
from .models import Message, Participant

PAGE_SIZE = 50
POLL_LIMIT = 200


@login_required
def inbox(request):
    return render(request, "chat/inbox.html")


def api_login_required(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({"error": "Sesi habis, login lagi."}, status=401)
        return view(request, *args, **kwargs)

    return wrapper


def _body(request):
    """Parse body JSON jadi dict. Return None kalau bukan JSON object yang valid."""
    try:
        data = json.loads(request.body or b"{}")
    except (ValueError, UnicodeDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _int_or_none(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _participation(request, room_id):
    return get_object_or_404(
        Participant.objects.select_related("conversation"), conversation_id=room_id, user=request.user
    )


@api_login_required
@require_GET
def api_rooms(request):
    return JsonResponse({"rooms": serializers.rooms_for(request.user)})


@api_login_required
@require_GET
def api_messages(request, room_id):
    """Tiga mode:
       (tanpa param) -> 50 pesan terakhir, dipakai waktu buka ruang
       ?after=<id>   -> pesan yang lebih baru dari id itu (polling) + status reaksi terbaru
       ?before=<id>  -> 50 pesan sebelum id itu (tombol 'OLDER')
    Membuka ruang (mode 1 & 2) otomatis menandai pesan sebagai terbaca."""
    part = _participation(request, room_id)
    conv = part.conversation
    qs = serializers.message_qs(conv, request.user)
    after = _int_or_none(request.GET.get("after"))
    before = _int_or_none(request.GET.get("before"))

    reactions = {}
    has_more = False
    if after is not None:
        rows = list(qs.filter(id__gt=after).order_by("id")[:POLL_LIMIT])
        recent = list(
            Message.objects.filter(conversation=conv, kind=Message.Kind.TEXT)
            .order_by("-id")
            .values_list("id", flat=True)[:PAGE_SIZE]
        )
        reactions = serializers.reaction_state(recent, request.user)
    else:
        base = qs.filter(id__lt=before) if before is not None else qs
        newest_first = list(base.order_by("-id")[: PAGE_SIZE + 1])
        has_more = len(newest_first) > PAGE_SIZE
        rows = newest_first[:PAGE_SIZE][::-1]

    if before is None:
        services.mark_read(part)

    return JsonResponse(
        {
            "messages": [serializers.message_dict(m, request.user) for m in rows],
            "has_more": has_more,
            "reactions": reactions,
            "typing": services.typing_names(conv, request.user),
        }
    )


@api_login_required
@require_POST
def api_send(request, room_id):
    part = _participation(request, room_id)
    data = _body(request)
    if data is None:
        return JsonResponse({"error": "Request gak valid."}, status=400)
    try:
        msg = services.send_message(part.conversation, request.user, data.get("text"), data.get("reply_to"))
    except services.ChatError as e:
        return JsonResponse({"error": str(e)}, status=400)
    msg = serializers.message_qs(part.conversation, request.user).get(pk=msg.pk)
    return JsonResponse({"message": serializers.message_dict(msg, request.user)}, status=201)


@api_login_required
@require_POST
def api_typing(request, room_id):
    part = _participation(request, room_id)
    services.set_typing(part.conversation, request.user)
    return JsonResponse({"ok": True})


@api_login_required
@require_POST
def api_react(request, message_id):
    msg = (
        Message.objects.filter(pk=message_id, conversation__participants__user=request.user)
        .select_related("conversation")
        .first()
    )
    if msg is None:
        return JsonResponse({"error": "Pesan gak ketemu."}, status=404)
    if msg.kind != Message.Kind.TEXT:
        return JsonResponse({"error": "Pesan sistem gak bisa di-react."}, status=400)
    reacted, count = services.toggle_reaction(msg, request.user)
    return JsonResponse({"reacted": reacted, "count": count})


@api_login_required
@require_GET
def api_contacts(request):
    """Orang yang boleh di-chat (anggota tim yang sama / match). Kosong buat user baru."""
    items = []
    for user, via in services.contacts_for(request.user):
        d = serializers.user_dict(user, with_role=True)
        d["via"] = via
        items.append(d)
    return JsonResponse({"contacts": items})


@api_login_required
@require_POST
def api_dm(request):
    """Buka (atau bikin) DM dengan {"username": "..."}."""
    data = _body(request)
    username = data.get("username") if data else None
    if not isinstance(username, str) or not username:
        return JsonResponse({"error": "Username gak valid."}, status=400)
    other = get_user_model().objects.filter(username=username).first()
    if other is None:
        return JsonResponse({"error": "User gak ketemu."}, status=404)
    if not services.can_dm(request.user, other):
        return JsonResponse(
            {"error": "Kamu baru bisa DM orang yang satu tim atau udah match sama kamu."}, status=403
        )
    conv, created = services.get_or_create_dm(request.user, other)
    return JsonResponse({"room_id": conv.pk, "created": created})
