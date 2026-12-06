"""Logika bisnis chat. View, app lain (teams/matching), dan management command semuanya lewat sini.

=== KONTRAK BUAT APP LAIN (Teams / Matching) ===
Panggil fungsi-fungsi ini, jangan bikin Conversation/Message manual:

  # Matching: dua orang match -> DM-nya kebuka
  from chat.services import get_or_create_dm
  get_or_create_dm(match.user_a, match.user_b)

  # Teams: tim dibuat -> chat tim kebuka (leader otomatis masuk)
  from chat.services import ensure_team_chat
  ensure_team_chat(team.pk, team.nama, members=[team.leader], competition=team.competition)

  # Teams: join request diterima / anggota keluar atau di-kick
  from chat.services import add_team_member, remove_team_member
  add_team_member(team.pk, user)
  remove_team_member(team.pk, user)
"""
from django.apps import apps
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import FieldError
from django.db import transaction
from django.db.models import Max, Q
from django.urls import reverse

from notifications.models import Notification
from notifications.services import notify

from .models import Conversation, Message, MessageReaction, Participant
from .serializers import display_name

MAX_TEXT = 500
TYPING_TTL = 5  # detik


class ChatError(Exception):
    """Error yang pesannya aman ditampilkan ke user."""


# ---------- util ----------
def room_url(conversation_id):
    """URL tujuan kalau notif pesan diklik: inbox dengan ruang itu langsung kebuka."""
    return f"{reverse('chat:inbox')}?room={conversation_id}"


def _dm_key(user_a_id, user_b_id):
    a, b = sorted([user_a_id, user_b_id])
    return f"{a}:{b}"


def _latest_message_id(conversation):
    return Message.objects.filter(conversation=conversation).aggregate(m=Max("id"))["m"] or 0


# ---------- bikin ruang ----------
def get_or_create_dm(user_a, user_b):
    """Ambil DM antara dua user, bikin kalau belum ada. Return (conversation, created)."""
    if user_a.pk == user_b.pk:
        raise ChatError("Gak bisa chat sama diri sendiri.")
    with transaction.atomic():
        conv, created = Conversation.objects.get_or_create(
            dm_key=_dm_key(user_a.pk, user_b.pk), defaults={"type": Conversation.Type.DM}
        )
        if created:
            Participant.objects.bulk_create(
                [Participant(conversation=conv, user=user_a), Participant(conversation=conv, user=user_b)]
            )
    return conv, created


def ensure_team_chat(team_id, name, members=(), competition=None):
    """Bikin (atau ambil) chat tim untuk team_id. Aman dipanggil berulang."""
    conv, created = Conversation.objects.get_or_create(
        team_id=team_id,
        defaults={"type": Conversation.Type.GROUP, "name": name, "competition": competition},
    )
    if created:
        post_system(conv, "Tim dibuat")
    else:
        changed = []
        if name and conv.name != name:
            conv.name = name
            changed.append("name")
        if competition is not None and conv.competition_id != competition.pk:
            conv.competition = competition
            changed.append("competition")
        if changed:
            conv.save(update_fields=changed)
    for user in members:
        add_member(conv, user, announce=not created)
    return conv


def add_member(conversation, user, announce=True):
    """Masukin user ke ruang. Return True kalau baru masuk. Pesan lama dianggap udah 'dibaca'."""
    _, created = Participant.objects.get_or_create(
        conversation=conversation, user=user, defaults={"last_read_id": _latest_message_id(conversation)}
    )
    if created and announce:
        post_system(conversation, f"{display_name(user)} bergabung")
    return created


def remove_member(conversation, user, announce=True):
    deleted, _ = Participant.objects.filter(conversation=conversation, user=user).delete()
    if deleted and announce:
        post_system(conversation, f"{display_name(user)} keluar")
    return bool(deleted)


def add_team_member(team_id, user):
    conv = Conversation.objects.filter(team_id=team_id).first()
    return add_member(conv, user) if conv else False


def remove_team_member(team_id, user):
    conv = Conversation.objects.filter(team_id=team_id).first()
    return remove_member(conv, user) if conv else False


# ---------- kirim pesan ----------
def post_system(conversation, text):
    msg = Message.objects.create(conversation=conversation, kind=Message.Kind.SYSTEM, text=text[:MAX_TEXT])
    Conversation.objects.filter(pk=conversation.pk).update(last_message_at=msg.created_at)
    return msg


def send_message(conversation, user, text, reply_to_id=None):
    """Validasi + simpan pesan + update ruang + kirim notifikasi. Caller harus udah cek user ∈ ruang."""
    if not isinstance(text, str):
        raise ChatError("Pesan gak valid.")
    text = text.strip()
    if not text:
        raise ChatError("Pesan kosong.")
    if len(text) > MAX_TEXT:
        raise ChatError(f"Pesan kepanjangan (maks {MAX_TEXT} karakter).")

    reply = None
    if reply_to_id not in (None, ""):
        try:
            reply_to_id = int(reply_to_id)
        except (TypeError, ValueError):
            raise ChatError("Pesan yang dibalas gak valid.")
        reply = Message.objects.filter(pk=reply_to_id, conversation=conversation).first()
        if reply is None:
            raise ChatError("Pesan yang dibalas gak ketemu.")

    with transaction.atomic():
        msg = Message.objects.create(conversation=conversation, sender=user, text=text, reply_to=reply)
        Conversation.objects.filter(pk=conversation.pk).update(last_message_at=msg.created_at)
        # pengirim jelas udah baca semuanya sampai pesannya sendiri
        Participant.objects.filter(conversation=conversation, user=user).update(last_read_id=msg.pk)

    _notify_recipients(conversation, msg, user)
    return msg


def _notify_recipients(conversation, msg, sender):
    """Satu notif 'pesan baru' per ruang selama belum dibuka (biar badge gak spam tiap pesan)."""
    url = room_url(conversation.pk)
    if conversation.type == Conversation.Type.DM:
        label = f"Pesan baru dari {display_name(sender)}"
    else:
        label = f"Pesan baru di {conversation.name or 'chat tim'}"
    others = Participant.objects.filter(conversation=conversation).exclude(user=sender).select_related("user")
    for p in others:
        already = Notification.objects.filter(
            recipient=p.user, type=Notification.Type.MESSAGE, url=url, is_read=False
        ).exists()
        if not already:
            notify(p.user, Notification.Type.MESSAGE, label[:255], url)


# ---------- baca / reaksi / typing ----------
def mark_read(participant):
    """Tandai semua pesan di ruang ini udah dibaca + bersihin notif pesannya. Return True kalau ada perubahan."""
    latest = _latest_message_id(participant.conversation_id)
    changed = Participant.objects.filter(pk=participant.pk, last_read_id__lt=latest).update(last_read_id=latest)
    if changed:
        Notification.objects.filter(
            recipient_id=participant.user_id,
            type=Notification.Type.MESSAGE,
            url=room_url(participant.conversation_id),
            is_read=False,
        ).update(is_read=True)
    return bool(changed)


def toggle_reaction(message, user):
    """Return (reacted_sekarang, jumlah_reaksi)."""
    obj, created = MessageReaction.objects.get_or_create(message=message, user=user)
    if not created:
        obj.delete()
    return created, MessageReaction.objects.filter(message=message).count()


def _typing_key(conversation_id, user_id):
    return f"chat:typing:{conversation_id}:{user_id}"


def set_typing(conversation, user):
    # pakai cache Django (default: memori lokal). Cukup buat dev / 1 proses.
    # Kalau deploy multi-proses, set CACHES ke Redis/Memcached biar indikator ini konsisten.
    cache.set(_typing_key(conversation.pk, user.pk), 1, TYPING_TTL)


def typing_names(conversation, me):
    others = [
        p.user
        for p in Participant.objects.filter(conversation=conversation)
        .exclude(user=me)
        .select_related("user", "user__profile")
    ]
    keys = {_typing_key(conversation.pk, u.pk): u for u in others}
    hits = cache.get_many(list(keys))
    return [display_name(keys[k]) for k in hits]


# ---------- siapa yang boleh di-DM ----------
def _teammate_ids(user):
    my_groups = Participant.objects.filter(user=user, conversation__type=Conversation.Type.GROUP).values(
        "conversation"
    )
    return set(
        Participant.objects.filter(conversation__in=my_groups).exclude(user=user).values_list("user_id", flat=True)
    )


def _matched_ids(user):
    """Orang yang udah match sama user. Otomatis aktif kalau app matching punya model `Match`
    dengan field `user_a` & `user_b` (sesuai rencana di matching/models.py). Kalau belum ada: kosong."""
    try:
        Match = apps.get_model("matching", "Match")
        rows = list(Match.objects.filter(Q(user_a=user) | Q(user_b=user)).values_list("user_a_id", "user_b_id"))
    except (LookupError, FieldError):
        return set()
    ids = {i for pair in rows for i in pair}
    ids.discard(user.pk)
    return ids


def _contact_via(user):
    """{user_id: 'team' | 'match'} -- orang yang boleh di-DM."""
    via = {uid: "team" for uid in _teammate_ids(user)}
    for uid in _matched_ids(user):
        via.setdefault(uid, "match")
    return via


def can_dm(user, other):
    if user.pk == other.pk or not other.is_active:
        return False
    # DEV ONLY: CHAT_OPEN_DM=True di settings -> bebas DM siapa aja (buat tes sebelum Team/Match jadi)
    if getattr(settings, "CHAT_OPEN_DM", False):
        return True
    if Conversation.objects.filter(dm_key=_dm_key(user.pk, other.pk)).exists():
        return True
    return other.pk in _contact_via(user)


def contacts_for(user):
    """Daftar [(user, via)] untuk tombol NEW CHAT. Kosong kalau belum punya tim / match."""
    User = get_user_model()
    if getattr(settings, "CHAT_OPEN_DM", False):
        via = {u: "open" for u in User.objects.filter(is_active=True).exclude(pk=user.pk).values_list("pk", flat=True)[:50]}
    else:
        via = _contact_via(user)
    users = (
        User.objects.filter(pk__in=list(via), is_active=True)
        .select_related("profile")
        .prefetch_related("profile__skills")
        .order_by("username")
    )
    return [(u, via[u.pk]) for u in users]
