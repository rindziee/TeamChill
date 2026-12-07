"""Logika Discover (swipe/match). View cuma manggil fungsi di sini."""
from django.db import transaction
from django.db.models import Q

from chat.services import get_or_create_dm, room_url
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


def _card(sp):
    """PartnerSearch -> dict buat kartu di frontend."""
    profile = getattr(sp.user, "profile", None)
    skills = [s.name for s in profile.skills.all()] if profile is not None else []
    meta_bits = []
    if profile is not None:
        if profile.jurusan:
            meta_bits.append(profile.jurusan)
        if profile.angkatan:
            meta_bits.append(f"UI {profile.angkatan}")
    return {
        "id": sp.user_id,
        "name": display_name(sp.user),
        "meta": " · ".join(meta_bits),
        "role": skills[0] if skills else (profile.jurusan if profile is not None else ""),
        "competition": sp.competition.name,
        "competition_id": sp.competition_id,
        "bio": sp.note or (profile.bio if profile is not None else ""),
        "tags": skills[:5],
        "photo": profile.foto.url if profile is not None and profile.foto else "",
        "color": user_color(sp.user),
    }


def cards_for(user, competition=None):
    """Kartu PartnerSearch aktif yang belum di-swipe user ini."""
    qs = (
        PartnerSearch.objects.filter(is_active=True)
        .exclude(user=user)
        .select_related("user__profile", "competition")
        .prefetch_related("user__profile__skills")
        .order_by("-created_at")
    )
    if competition is not None:
        qs = qs.filter(competition=competition)
    swiped = Swipe.objects.filter(from_user=user).values("to_user")
    qs = qs.exclude(user__in=swiped)
    return [_card(sp) for sp in qs[:30]]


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
        if liked and Swipe.objects.filter(from_user=other, to_user=user, liked=True).exists():
            match, created = _get_or_create_match(user, other, competition)
            conv, _ = get_or_create_dm(user, other)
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


def matches_for(user):
    """Daftar match user (buat strip 'MATCH KAMU')."""
    qs = (
        Match.objects.filter(Q(user_a=user) | Q(user_b=user))
        .select_related("user_a__profile", "user_b__profile")
        .order_by("-created_at")
    )
    items = []
    for m in qs:
        other = m.other(user)
        items.append({"id": other.pk, "name": display_name(other), "color": user_color(other)})
    return items
