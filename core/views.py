from datetime import date

from django.contrib.auth.decorators import login_required
from django.conf import settings
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from accounts.models import Profile
from competitions.models import Competition
from matching import services as matching
from matching.models import Match, PartnerSearch
from notifications.models import Notification
from teams import services as team_services
from teams.models import JoinRequest, Team, TeamMember

PALETTE = ["#ffd27a", "#6fe0ff", "#7dffb0", "#ff8ab8", "#b08aff"]
COMP_STYLE = [  # (warna ikon/pill, kelas tombol)
    ("#ffd27a", ""),
    ("#6fe0ff", "cy"),
    ("#7dffb0", "gr"),
]


def landing(request):
    if request.user.is_authenticated:
        return redirect("core:home")
    return render(request, "core/landing.html", {"debug": settings.DEBUG})


def _active_competition(request):
    comp_id = request.session.get("active_competition_id")
    return Competition.objects.approved().filter(pk=comp_id).first() if comp_id else None


def _days_left(comp):
    if comp.registration_deadline is None:
        return None
    return (comp.registration_deadline - date.today()).days


def _deadline_label(days):
    if days is None:
        return "OPEN"
    if days < 0:
        return "CLOSED"
    if days == 0:
        return "CLOSES TODAY"
    if days <= 7:
        return f"CLOSES IN {days} DAY{'S' if days != 1 else ''}"
    weeks = max(1, round(days / 7))
    return f"OPEN · {weeks}W LEFT"


def _open_competitions(limit=3):
    """Lomba yang masih buka (deadline belum lewat / belum diisi), + jumlah orang & tim yang lagi nyari."""
    today = date.today()
    qs = (
        Competition.objects.approved()
        .filter(Q(registration_deadline__isnull=True) | Q(registration_deadline__gte=today))
        .annotate(
            seekers=Count("partner_searches", filter=Q(partner_searches__is_active=True), distinct=True),
            forming=Count("teams", distinct=True),
        )
        .order_by("registration_deadline", "name")
    )
    items = []
    for i, c in enumerate(qs[:limit]):
        color, btn = COMP_STYLE[i % len(COMP_STYLE)]
        days = _days_left(c)
        size = (
            f"{c.min_team_size}–{c.max_team_size} Players"
            if c.min_team_size != c.max_team_size
            else f"{c.max_team_size} Players"
        )
        items.append(
            {
                "obj": c,
                "color": color,
                "btn": btn,
                "pill": _deadline_label(days),
                "urgent": days is not None and days <= 7,
                "meta": " · ".join(x for x in (size, c.category) if x),
                "seekers": c.seekers,
                "forming": c.forming,
                "find_url": f"{reverse('matching:swipe')}?competition={c.pk}",
            }
        )
    return items


def _ticker(open_comps, looking_now):
    items = []
    for c in open_comps:
        if c["urgent"]:
            items.append(("★", c["obj"].name.upper(), c["pill"]))
        else:
            items.append(("◆", c["obj"].name.upper(), f"{c['forming']} TEAMS FORMING"))
    items.append(("♥", f"{looking_now} STUDENTS", "LOOKING FOR TEAM TODAY"))
    return items


@login_required
def home(request):
    user = request.user
    profile = getattr(user, "profile", None)
    display_name = (
        profile.nama_lengkap if profile else (user.get_full_name() or user.username)
    )
    active = _active_competition(request)

    # ---- tim saya (Home <-> Tim <-> Chat) ----
    memberships = list(
        TeamMember.objects.filter(user=user)
        .select_related("team__competition", "team__leader__profile")
        .order_by("-joined_at")
    )
    my_teams = [m.team for m in memberships]
    active_team = next((t for t in my_teams if active and t.competition_id == active.pk), None)
    if active_team is None and my_teams:
        active_team = my_teams[0]

    team_ctx = None
    if active_team is not None:
        members = []
        for i, m in enumerate(
            active_team.members.select_related("user__profile").prefetch_related("user__profile__skills")
        ):
            who = matching.display_name(m.user)
            prof = getattr(m.user, "profile", None)
            first_skill = next((s.name for s in prof.skills.all()[:1]), "") if prof else ""
            role = "Leader" if m.user_id == active_team.leader_id else (m.role or first_skill or "Member")
            members.append({"label": f"{who} — {role}", "color": PALETTE[i % len(PALETTE)]})
        needs = [s.name for s in active_team.skills_wanted.all()]
        team_ctx = {
            "obj": active_team,
            "members": members,
            "needs": ", ".join(needs),
            "full": active_team.is_full,
            "slots": active_team.slots,
            "taken": active_team.slots_taken,
            "chat_url": team_services.team_chat_url(active_team),
            "board_url": f"{reverse('teams:list')}?competition={active_team.competition_id}#team-{active_team.pk}",
        }

    # ---- undangan & request (dari app Tim) ----
    led_ids = [t.pk for t in my_teams if t.leader_id == user.pk]
    incoming = list(
        JoinRequest.objects.filter(team_id__in=led_ids, status=JoinRequest.Status.PENDING)
        .select_related("user__profile", "team")
        .prefetch_related("user__profile__skills")
        .order_by("created_at")
    )
    outgoing = list(
        JoinRequest.objects.filter(user=user, status=JoinRequest.Status.PENDING)
        .select_related("team")
        .order_by("-created_at")
    )
    requests_ctx = [
        {
            "pk": jr.pk,
            "who": matching.display_name(jr.user),
            "skill": next((s.name for s in getattr(jr.user, "profile").skills.all()[:1]), "")
            if getattr(jr.user, "profile", None)
            else "",
            "team": jr.team.nama,
            "pesan": jr.pesan,
        }
        for jr in incoming
    ]

    # ---- rekomendasi partner (sumbernya sama dengan Discover) ----
    recommended = matching.recommended_for(user, active, limit=3)

    # ---- tim yang lagi recruiting ----
    my_pending_ids = {jr.team_id for jr in outgoing}
    recruit_qs = (
        Team.objects.select_related("competition")
        .prefetch_related("members", "skills_wanted")
        .exclude(members__user=user)
        .order_by("-created_at")
    )
    if active is not None:
        recruit_qs = recruit_qs.filter(competition=active)
    recruiting = []
    for t in recruit_qs:
        if t.is_full:
            continue
        recruiting.append(
            {
                "obj": t,
                "need": ", ".join(s.name for s in t.skills_wanted.all()),
                "requested": t.pk in my_pending_ids,
            }
        )
        if len(recruiting) >= 3:
            break

    # ---- lomba terbuka + ticker ----
    open_comps = _open_competitions()
    looking_now = (
        PartnerSearch.objects.filter(is_active=True, user__is_active=True)
        .exclude(user__profile__status="in_team")
        .values("user")
        .distinct()
        .count()
    )

    match_count = Match.objects.filter(Q(user_a=user) | Q(user_b=user)).count()
    pending_updates = len(requests_ctx)
    unread = Notification.objects.filter(recipient=user, is_read=False).count()

    return render(
        request,
        "core/home.html",
        {
            "competitions": Competition.objects.approved(),
            "profile": profile,
            "display_name": display_name,
            "open_to_team": not (profile and profile.status == "in_team"),
            "match_count": match_count,
            "team_count": len(my_teams),
            "pending_updates": pending_updates,
            "unread_count": unread,
            "recommended": recommended,
            "team": team_ctx,
            "requests": requests_ctx,
            "outgoing": [{"team": jr.team.nama, "competition": jr.team.competition.name} for jr in outgoing],
            "recruiting": recruiting,
            "open_comps": open_comps,
            "ticker": _ticker(open_comps, looking_now),
        },
    )


@login_required
@require_POST
def toggle_open(request):
    """Toggle 'Open to team' di Home. Disimpan di Profile.status, jadi Discover ikut nyembunyiin /
    nampilin kamu."""
    profile = Profile.objects.filter(user=request.user).first()
    if profile is None:
        return JsonResponse({"error": "Isi profil dulu."}, status=400)
    on = profile.status == "in_team"  # sebelumnya off -> sekarang on
    profile.status = "looking" if on else "in_team"
    profile.save(update_fields=["status"])
    return JsonResponse({"open": on})
