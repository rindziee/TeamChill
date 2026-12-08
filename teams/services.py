"""Logika tim: create/join/approve/leave. Menyambung ke chat grup + notifikasi."""
from django.db import transaction
from django.urls import reverse

from chat.services import ensure_team_chat, remove_team_member, room_url
from notifications.models import Notification
from notifications.services import notify

from .models import JoinRequest, Team, TeamMember


class TeamError(Exception):
    """Pesan error yang aman ditampilkan ke user."""


def display_name(user):
    profile = getattr(user, "profile", None)
    if profile is not None and profile.nama_lengkap:
        return profile.nama_lengkap
    return user.get_full_name() or user.username


def _team_url(team):
    # ?competition=... biar tim-nya pasti muncul walau filter lomba aktif beda
    return f"{reverse('teams:list')}?competition={team.competition_id}#team-{team.pk}"


def team_conversation(team):
    """Ruang chat tim ini. Dibikin (beserta semua anggotanya) kalau belum ada, jadi data lama /
    hasil seed yang belum punya chat tetap nyambung."""
    members = [m.user for m in team.members.select_related("user__profile")]
    return ensure_team_chat(team.pk, team.nama, members=members, competition=team.competition)


def team_chat_url(team):
    return room_url(team_conversation(team).pk)


def create_team(leader, competition, nama, deskripsi="", max_members=4, skills=()):
    nama = (nama or "").strip()
    if not nama:
        raise TeamError("Nama tim wajib diisi.")
    max_members = max(1, int(max_members or 1))
    with transaction.atomic():
        team = Team.objects.create(
            nama=nama,
            competition=competition,
            deskripsi=deskripsi or "",
            max_members=max_members,
            leader=leader,
        )
        if skills:
            team.skills_wanted.set(skills)
        TeamMember.objects.create(team=team, user=leader, role="Leader")
        ensure_team_chat(team.pk, team.nama, members=[leader], competition=competition)
    return team


def request_join(team, user, pesan=""):
    if team.is_member(user):
        raise TeamError("Kamu sudah anggota tim ini.")
    if team.leader_id == user.pk:
        raise TeamError("Kamu leader tim ini.")
    if team.is_full:
        raise TeamError("Tim ini sudah penuh.")

    jr, created = JoinRequest.objects.get_or_create(
        team=team, user=user, defaults={"pesan": pesan or ""}
    )
    if not created:
        if jr.status == JoinRequest.Status.PENDING:
            raise TeamError("Permintaanmu masih menunggu persetujuan.")
        if jr.status == JoinRequest.Status.ACCEPTED:
            raise TeamError("Kamu sudah anggota tim ini.")
        jr.status = JoinRequest.Status.PENDING
        jr.pesan = pesan or ""
        jr.save(update_fields=["status", "pesan"])

    notify(
        team.leader,
        Notification.Type.JOIN_REQUEST,
        f"{display_name(user)} mau join {team.nama}",
        _team_url(team),
    )
    return jr


def accept_request(jr, by_user):
    if jr.team.leader_id != by_user.pk:
        raise TeamError("Cuma leader yang bisa approve request.")
    if jr.status != JoinRequest.Status.PENDING:
        raise TeamError("Request ini sudah diproses.")
    if jr.team.is_full:
        raise TeamError("Tim sudah penuh.")

    with transaction.atomic():
        jr.status = JoinRequest.Status.ACCEPTED
        jr.save(update_fields=["status"])
        TeamMember.objects.get_or_create(team=jr.team, user=jr.user)
        # pastiin chat tim ada & anggota baru langsung masuk (aman dipanggil berulang)
        conv = team_conversation(jr.team)
        notify(
            jr.user,
            Notification.Type.JOIN_ACCEPTED,
            f"Kamu diterima di tim {jr.team.nama}. Buka chat tim yuk!",
            room_url(conv.pk),
        )
    return jr.team


def reject_request(jr, by_user):
    if jr.team.leader_id != by_user.pk:
        raise TeamError("Cuma leader yang bisa menolak request.")
    if jr.status != JoinRequest.Status.PENDING:
        raise TeamError("Request ini sudah diproses.")
    jr.status = JoinRequest.Status.REJECTED
    jr.save(update_fields=["status"])
    notify(
        jr.user,
        Notification.Type.JOIN_REJECTED,
        f"Request join kamu ke {jr.team.nama} ditolak",
        _team_url(jr.team),
    )
    return jr.team


def leave_team(team, user):
    if team.leader_id == user.pk:
        raise TeamError("Leader gak bisa keluar. Hapus tim kalau mau bubar.")
    deleted, _ = TeamMember.objects.filter(team=team, user=user).delete()
    if not deleted:
        raise TeamError("Kamu bukan anggota tim ini.")
    remove_team_member(team.pk, user)
    notify(
        team.leader,
        Notification.Type.OTHER,
        f"{display_name(user)} keluar dari {team.nama}",
        _team_url(team),
    )
    return team


def delete_team(team, by_user):
    if team.leader_id != by_user.pk:
        raise TeamError("Cuma leader yang bisa menghapus tim.")
    from chat.models import Conversation

    Conversation.objects.filter(team_id=team.pk).delete()
    team.delete()
