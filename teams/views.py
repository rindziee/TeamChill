from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from competitions.models import Competition

from . import services
from .forms import TeamForm
from .models import JoinRequest, Team, TeamMember


def _active_competition(request):
    if "competition" in request.GET:
        value = request.GET.get("competition")
        if value in ("", "all", "0"):
            return None
        return Competition.objects.approved().filter(pk=value).first()
    comp_id = request.session.get("active_competition_id")
    if not comp_id:
        return None
    return Competition.objects.approved().filter(pk=comp_id).first()


@login_required
def team_list(request):
    competition = _active_competition(request)
    qs = (
        Team.objects.select_related("competition", "leader__profile")
        .prefetch_related(
            "members__user__profile",
            "members__user__profile__skills",
            "skills_wanted",
        )
        .order_by("-created_at")
    )
    if competition is not None:
        qs = qs.filter(competition=competition)
    teams = list(qs)

    my_memberships = set(
        TeamMember.objects.filter(user=request.user).values_list("team_id", flat=True)
    )
    my_pending = set(
        JoinRequest.objects.filter(user=request.user, status=JoinRequest.Status.PENDING).values_list(
            "team_id", flat=True
        )
    )
    led_ids = [t.pk for t in teams if t.leader_id == request.user.pk]
    incoming = {}
    for jr in (
        JoinRequest.objects.filter(team_id__in=led_ids, status=JoinRequest.Status.PENDING)
        .select_related("user__profile", "team")
        .order_by("created_at")
    ):
        incoming.setdefault(jr.team_id, []).append(jr)

    for t in teams:
        t.mine = t.pk in my_memberships
        t.chat_url = services.team_chat_url(t) if t.pk in my_memberships else ""
        t.requested = t.pk in my_pending
        t.can_manage = t.leader_id == request.user.pk
        t.incoming = incoming.get(t.pk, [])

    return render(
        request,
        "teams/team_list.html",
        {
            "teams": teams,
            "competitions": Competition.objects.approved(),
            "active": competition,
            "all_mode": competition is None,
        },
    )


@login_required
def team_create(request):
    competition = _active_competition(request)
    initial = {"competition": competition}
    if competition is not None:
        initial["max_members"] = competition.max_team_size
    form = TeamForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        try:
            team = services.create_team(
                request.user,
                data["competition"],
                data["nama"],
                data["deskripsi"],
                data["max_members"],
                data["skills_wanted"],
            )
        except services.TeamError as exc:
            messages.error(request, str(exc))
        else:
            messages.success(request, f"Tim {team.nama} berhasil dibuat!")
            return redirect("teams:list")
    return render(
        request,
        "teams/team_form.html",
        {"form": form, "active": competition, "competitions": Competition.objects.approved()},
    )


@login_required
@require_POST
def team_join(request, pk):
    team = get_object_or_404(Team, pk=pk)
    try:
        services.request_join(team, request.user, request.POST.get("pesan", ""))
    except services.TeamError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, f"Permintaan join ke {team.nama} terkirim. Tunggu leader approve.")
    return redirect(_back(request))


@login_required
@require_POST
def team_leave(request, pk):
    team = get_object_or_404(Team, pk=pk)
    try:
        services.leave_team(team, request.user)
    except services.TeamError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, f"Kamu keluar dari {team.nama}.")
    return redirect(_back(request))


@login_required
@require_POST
def team_delete(request, pk):
    team = get_object_or_404(Team, pk=pk)
    try:
        services.delete_team(team, request.user)
    except services.TeamError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, f"Tim {team.nama} dihapus.")
    return redirect(_back(request))


@login_required
@require_POST
def request_accept(request, pk):
    jr = get_object_or_404(JoinRequest, pk=pk, team__leader=request.user)
    try:
        team = services.accept_request(jr, request.user)
    except services.TeamError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, f"{services.display_name(jr.user)} masuk ke {team.nama}.")
    return redirect(_back(request))


@login_required
@require_POST
def request_reject(request, pk):
    jr = get_object_or_404(JoinRequest, pk=pk, team__leader=request.user)
    try:
        services.reject_request(jr, request.user)
    except services.TeamError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, f"Request {services.display_name(jr.user)} ditolak.")
    return redirect(_back(request))


def _back(request):
    ref = request.META.get("HTTP_REFERER")
    if ref and ref.startswith(request.build_absolute_uri("/")):
        return ref
    return reverse("teams:list")
