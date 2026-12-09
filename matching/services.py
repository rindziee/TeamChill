"""Logika Discover (swipe/match). View cuma manggil fungsi di sini."""
from django.db import transaction
from django.db.models import Prefetch, Q
from django.urls import reverse

from accounts.models import Profile
from chat.services import get_or_create_dm, post_system, room_url
from notifications.models import Notification
from notifications.services import notify

from .models import Match, PartnerSearch, Swipe

PALETTE = ["#6fe0ff", "#ff7ad9", "#7dffb0", "#ffd86f", "#b9a8ff", "#ff9f6f"]


class MatchError(Exception):
    """Pesan error yang aman ditampilkan ke user."""


def display_name(user):
    profile = getattr(user, "profile", None)
    if profile is not None and profile.nama_lengkap:
        return profile.nama_lengkap
    return user.get_full_name() or user.username


def user_color(user):
    return PALETTE[user.pk % len(PALETTE)]


def sync_score(me, other_profile, wanted_ids=()):
    """Skor kecocokan 0-100 antara `me` dan profil lain, atau None kalau belum bisa dihitung.

    - Kalau dia nulis skill yang dicari (`wanted_ids`, dari PartnerSearch.skills_wanted): berapa persen
      yang kamu punya.
    - Kalau nggak: kemiripan skill (Jaccard) antara profil kamu dan profil dia.
    """
    my_profile = getattr(me, "profile", None)
    if my_profile is None:
        return None
    mine = {s.pk for s in my_profile.skills.all()}
    if not mine:
        return None
    wanted = set(wanted_ids)
    if wanted:
        return round(100 * len(mine & wanted) / len(wanted))
    theirs = {s.pk for s in other_profile.skills.all()}
    union = mine | theirs
    if not union:
        return None
    return round(100 * len(mine & theirs) / len(union))


def _card(profile, me=None, search=None):
    """Profil (+ PartnerSearch kalau dia milih lomba tertentu) -> dict buat kartu di frontend."""
    user = profile.user
    skills = [s.name for s in profile.skills.all()]
    meta_bits = []
    if profile.jurusan:
        meta_bits.append(profile.jurusan)
    if profile.angkatan:
        meta_bits.append(f"UI {profile.angkatan}")
    wanted = [s.pk for s in search.skills_wanted.all()] if search is not None else []
    return {
        "id": user.pk,
        "name": display_name(user),
        "meta": " · ".join(meta_bits),
        "role": skills[0] if skills else profile.jurusan,
        # kosong = dia cari buat SEMUA lomba (belum milih lomba tertentu di Home)
        "competition": search.competition.name if search is not None else "",
        "competition_id": search.competition_id if search is not None else None,
        "bio": (search.note if search is not None and search.note else profile.bio),
        "tags": skills[:5],
        "photo": profile.foto.url if profile.foto else "",
        "color": user_color(user),
        "sync": sync_score(me, profile, wanted) if me is not None else None,
    }


def cards_for(user, competition=None, focus_id=None):
    """Kartu Discover / Recommended buat `user`.

    - Tanpa filter lomba (default "SEMUA"): semua user yang sudah punya profil dan "Open to team".
      Gak perlu milih lomba dulu.
    - Dengan filter lomba X: cuma user yang spesifik milih lomba X di Home (punya PartnerSearch aktif X).
    - Yang sudah pernah kamu swipe, yang "Not looking", dan akun nonaktif gak muncul.
    - `focus_id`: taruh kartu orang ini di paling depan (tombol INSPECT di Home).
    """
    base = (
        Profile.objects.filter(user__is_active=True)
        .exclude(user=user)
        .exclude(status="in_team")
        .exclude(user__in=Swipe.objects.filter(from_user=user).values("to_user"))
        .select_related("user")
        .prefetch_related(
            "skills",
            Prefetch(
                "user__partner_searches",
                queryset=PartnerSearch.objects.filter(is_active=True)
                .select_related("competition")
                .prefetch_related("skills_wanted")
                .order_by("-created_at"),
                to_attr="active_searches",
            ),
        )
        .order_by("-pk")
    )
    qs = base
    if competition is not None:
        qs = qs.filter(
            user__partner_searches__competition=competition, user__partner_searches__is_active=True
        )

    def search_for(profile):
        searches = profile.user.active_searches
        if competition is not None:
            return next((x for x in searches if x.competition_id == competition.pk), None)
        return searches[0] if searches else None

    cards, seen = [], set()
    if focus_id:
        # kartu fokus dicari tanpa filter lomba, biar INSPECT dari Home selalu ketemu
        focus = base.filter(user_id=focus_id).first()
        if focus is not None:
            cards.append(_card(focus, user, search_for(focus)))
            seen.add(focus.user_id)
    for profile in qs[:60]:
        if profile.user_id in seen:
            continue
        seen.add(profile.user_id)
        cards.append(_card(profile, user, search_for(profile)))
        if len(cards) >= 30:
            break
    return cards


def recommended_for(user, competition=None, limit=3):
    """Top partner buat Home: kartu yang sama persis dengan Discover, diurut skor kecocokan."""
    cards = cards_for(user, competition)
    cards.sort(key=lambda c: (c["sync"] is None, -(c["sync"] or 0)))
    return cards[:limit]


def _get_or_create_match(user, other, competition):
    a, b = sorted([user, other], key=lambda u: u.pk)
    return Match.objects.get_or_create(user_a=a, user_b=b, competition=competition)


def record_swipe(user, other, competition, liked):
    """Simpan swipe. Kalau saling like -> bikin Match + DM + notif.

    Return (swipe, match, conversation). match/conversation None kalau belum match.
    """
    if user.pk == other.pk:
        raise MatchError("Gak bisa swipe diri sendiri.")
    if not other.is_active:
        raise MatchError("User ini udah gak aktif.")

    with transaction.atomic():
        swipe, _ = Swipe.objects.update_or_create(
            from_user=user, to_user=other, competition=competition, defaults={"liked": liked}
        )
        match = None
        conv = None
        mutual = liked and Swipe.objects.filter(from_user=other, to_user=user, liked=True).exists()
        if liked and not mutual:
            _notify_like(other, competition)
        if mutual:
            match, created = _get_or_create_match(user, other, competition)
            conv, dm_created = get_or_create_dm(user, other)
            if dm_created:
                post_system(
                    conv,
                    "Kalian match" + (f" di {competition.name}" if competition else "") + "! Mulai ngobrol yuk.",
                )
            if created:
                url = room_url(conv.pk)
                notify(
                    user,
                    Notification.Type.MATCH,
                    f"Kamu match dengan {display_name(other)}! Mulai chat yuk.",
                    url,
                )
                notify(
                    other,
                    Notification.Type.MATCH,
                    f"Kamu match dengan {display_name(user)}! Mulai chat yuk.",
                    url,
                )
    return swipe, match, conv


def _notify_like(other, competition):
    """'Ada yang like kamu' -> satu notif belum-dibaca per lomba (gak spam tiap like)."""
    url = reverse("matching:swipe") + (f"?competition={competition.pk}" if competition else "")
    if Notification.objects.filter(
        recipient=other, type=Notification.Type.LIKE, url=url, is_read=False
    ).exists():
        return
    where = f" buat {competition.name}" if competition else ""
    notify(other, Notification.Type.LIKE, f"Ada yang like kamu{where}! Cek Discover.", url)


def matches_for(user):
    """Daftar match user (buat strip 'MATCH KAMU'). Tiap match bawa `room_id` DM-nya,
    jadi klik match = langsung buka chat. DM dibikin kalau belum ada (match lama / data seed)."""
    qs = (
        Match.objects.filter(Q(user_a=user) | Q(user_b=user))
        .select_related("user_a__profile", "user_b__profile", "competition")
        .order_by("-created_at")
    )
    items, seen = [], set()
    for m in qs:
        other = m.other(user)
        if other.pk in seen or not other.is_active:
            continue
        seen.add(other.pk)
        conv, _ = get_or_create_dm(user, other)
        items.append(
            {
                "id": other.pk,
                "name": display_name(other),
                "color": user_color(other),
                "room_id": conv.pk,
                "chat_url": room_url(conv.pk),
                "competition": m.competition.name if m.competition_id else "",
            }
        )
    return items

