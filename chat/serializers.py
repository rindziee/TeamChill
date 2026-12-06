"""Ubah model -> dict (JSON) buat dikirim ke frontend. Gak ada logika bisnis di sini."""
from django.db.models import Count, Exists, OuterRef, Subquery
from django.db.models.functions import Coalesce
from django.urls import NoReverseMatch, reverse

from .models import Conversation, Message, MessageReaction, Participant

# warna per user/ruang (diambil dari palet UI pixel-art), dipilih deterministik dari id
PALETTE = ["#6fe0ff", "#ff8ab8", "#7dffb0", "#b08aff", "#ffd27a"]


# ---------- identitas user ----------
def display_name(user):
    profile = getattr(user, "profile", None)
    if profile is not None and profile.nama_lengkap:
        return profile.nama_lengkap
    return user.get_full_name() or user.username


def user_role(user):
    """Teks kecil di bawah nama: 2 skill pertama, fallback ke jurusan."""
    profile = getattr(user, "profile", None)
    if profile is None:
        return ""
    names = [s.name for s in profile.skills.all()[:2]]
    return " / ".join(names) if names else profile.jurusan


def user_color(user):
    return PALETTE[user.pk % len(PALETTE)]


def photo_url(user):
    profile = getattr(user, "profile", None)
    if profile is not None and profile.foto:
        return profile.foto.url
    return ""


def profile_url(user):
    """Link ke profil orang lain. Otomatis aktif begitu app accounts punya URL bernama
    `accounts:profile_user` (args: username). Sebelum itu dikosongin biar gak jadi link 404."""
    try:
        return reverse("accounts:profile_user", args=[user.username])
    except NoReverseMatch:
        return ""


def user_dict(user, me=None, with_role=False):
    d = {
        "id": user.pk,
        "username": user.username,
        "name": display_name(user),
        "color": user_color(user),
        "photo": photo_url(user),
        "profile_url": profile_url(user),
    }
    if with_role:
        d["role"] = user_role(user)
    if me is not None:
        d["me"] = user.pk == me.pk
    return d


# ---------- pesan ----------
def message_qs(conversation, user):
    """Query pesan + jumlah reaksi + 'udah gue react belum', tanpa N+1."""
    return (
        Message.objects.filter(conversation=conversation)
        .select_related("sender", "sender__profile", "reply_to", "reply_to__sender", "reply_to__sender__profile")
        .annotate(
            reaction_count=Count("reactions"),
            reacted=Exists(MessageReaction.objects.filter(message=OuterRef("pk"), user=user)),
        )
    )


def message_dict(m, me):
    reply = None
    if m.reply_to_id:
        r = m.reply_to
        reply = {
            "id": r.pk,
            "text": r.text[:100],
            "name": display_name(r.sender) if r.sender_id else "",
        }
    return {
        "id": m.pk,
        "kind": m.kind,
        "text": m.text,
        "sender": user_dict(m.sender) if m.sender_id else None,
        "mine": m.sender_id == me.pk,
        "reply_to": reply,
        "created_at": m.created_at.isoformat(),
        "rx_count": m.reaction_count,
        "rx_mine": bool(m.reacted),
    }


def reaction_state(message_ids, user):
    """{id: {count, mine}} untuk polling (biar reaksi di pesan lama ikut ke-update)."""
    counts = {i: 0 for i in message_ids}
    for row in (
        MessageReaction.objects.filter(message_id__in=message_ids)
        .values("message_id")
        .annotate(n=Count("id"))
    ):
        counts[row["message_id"]] = row["n"]
    mine = set(
        MessageReaction.objects.filter(message_id__in=message_ids, user=user).values_list("message_id", flat=True)
    )
    return {str(i): {"count": counts[i], "mine": i in mine} for i in message_ids}


# ---------- daftar ruang (inbox) ----------
def rooms_for(user):
    unread_sq = (
        Message.objects.filter(
            conversation=OuterRef("conversation_id"),
            id__gt=OuterRef("last_read_id"),
            kind=Message.Kind.TEXT,
        )
        .exclude(sender=user)
        .order_by()
        .values("conversation")
        .annotate(c=Count("id"))
        .values("c")
    )
    last_qs = Message.objects.filter(conversation=OuterRef("conversation_id")).order_by("-id")

    parts = list(
        Participant.objects.filter(user=user)
        .select_related("conversation", "conversation__competition")
        .annotate(
            unread=Coalesce(Subquery(unread_sq), 0),
            last_text=Subquery(last_qs.values("text")[:1]),
            last_kind=Subquery(last_qs.values("kind")[:1]),
            last_sender_id=Subquery(last_qs.values("sender_id")[:1]),
        )
        .order_by("-conversation__last_message_at")
    )

    conv_ids = [p.conversation_id for p in parts]
    members = {}
    for p in (
        Participant.objects.filter(conversation_id__in=conv_ids)
        .select_related("user", "user__profile")
        .prefetch_related("user__profile__skills")
        .order_by("joined_at", "id")
    ):
        members.setdefault(p.conversation_id, []).append(p.user)

    return [_room_dict(p, members.get(p.conversation_id, []), user) for p in parts]


def _room_dict(p, member_users, me):
    c = p.conversation
    is_dm = c.type == Conversation.Type.DM
    others = [u for u in member_users if u.pk != me.pk]

    if is_dm:
        other = others[0] if others else None
        name = display_name(other) if other else "(akun tidak aktif)"
        sub = user_role(other) if other else ""
        color = user_color(other) if other else PALETTE[0]
        photo = photo_url(other) if other else ""
        competition, deadline = "", None
    else:
        comp = c.competition
        name = c.name or "Tim"
        competition = comp.name if comp else ""
        sub = competition or "Team chat"
        color = PALETTE[c.pk % len(PALETTE)]
        photo = ""
        deadline = comp.registration_deadline.isoformat() if comp and comp.registration_deadline else None

    last = None
    if p.last_text is not None:
        last = {
            "text": p.last_text[:80],
            "system": p.last_kind == Message.Kind.SYSTEM,
            "mine": p.last_sender_id == me.pk,
        }

    return {
        "id": c.pk,
        "kind": "dm" if is_dm else "party",
        "name": name,
        "sub": sub,
        "competition": competition,
        "deadline": deadline,
        "color": color,
        "photo": photo,
        "unread": p.unread,
        "pin": c.pin,
        "team_id": c.team_id,
        "last": last,
        "last_at": c.last_message_at.isoformat(),
        "members": [user_dict(u, me=me, with_role=True) for u in member_users],
    }
