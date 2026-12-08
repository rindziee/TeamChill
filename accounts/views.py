import logging
import xml.etree.ElementTree as ET
from urllib.parse import urlencode

import requests
from django.conf import settings
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse

from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .forms import AchievementForm, ProfileForm
from .models import Achievement, Profile, Skill

logger = logging.getLogger(__name__)

CAS_NS = {"cas": "http://www.yale.edu/tp/cas"}


def _sso_url(path, **params):
    return settings.SSO_SERVER_URL.rstrip("/") + path + ("?" + urlencode(params) if params else "")


def sso_login(request):
    ticket = request.GET.get("ticket")
    service = request.build_absolute_uri(reverse("accounts:login"))

    if not ticket:
        return redirect(_sso_url("/login", service=service))

    try:
        response = requests.get(
            _sso_url("/serviceValidate"),
            params={"ticket": ticket, "service": service},
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=10,
        )
        response.raise_for_status()
        root = ET.fromstring(response.content)
    except (requests.RequestException, ET.ParseError):
        logger.exception("Validasi tiket SSO gagal")
        return HttpResponse("Server SSO tidak bisa dihubungi / respons tidak valid", status=502)

    username = root.findtext("cas:authenticationSuccess/cas:user", namespaces=CAS_NS)

    if not username:
        # tiket ditolak: coba ulang login satu kali, habis itu nyerah (anti redirect loop)
        if not request.session.get("sso_retry"):
            request.session["sso_retry"] = True
            return redirect(_sso_url("/login", service=service))
        request.session.pop("sso_retry", None)
        return HttpResponse("Login SSO gagal", status=401)

    request.session.pop("sso_retry", None)

    User = get_user_model()
    user, created = User.objects.get_or_create(username=username)
    if created:
        user.set_unusable_password()  # akun SSO, nggak login pakai password
        user.save(update_fields=["password"])

    login(request, user, backend="django.contrib.auth.backends.ModelBackend")

    # user baru / belum isi profil -> langsung ke form profil
    if getattr(user, "profile", None) is None:
        return redirect("accounts:profile_edit")
    return redirect("core:home")


def dev_login(request):
    """Login cepat tanpa SSO buat testing lokal. Hanya aktif saat DEBUG.

    - /accounts/dev-login/            -> login sebagai user `dev` (dibuat otomatis + profil)
    - /accounts/dev-login/?user=budi  -> login sebagai user `budi` (dibuat kalau belum ada)
    """
    if not settings.DEBUG:
        raise Http404

    User = get_user_model()
    username = (request.GET.get("user") or "dev").strip() or "dev"
    user, created = User.objects.get_or_create(username=username)
    if created:
        user.set_unusable_password()
        user.save(update_fields=["password"])

    if getattr(user, "profile", None) is None:
        profile = Profile.objects.create(
            user=user,
            nama_lengkap=username.title(),
            handle=username[:16],
            jurusan="Computer Science",
            angkatan=2026,
            bio="Akun demo untuk testing tanpa SSO.",
        )
        profile.skills.set(Skill.objects.all()[:3])

    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    return redirect("core:home")


# TODO(accounts): profile_detail (lihat profil orang lain), portfolio & achievement CRUD
@login_required
def profile_edit(request):
    profile = getattr(request.user, "profile", None)
    is_new = profile is None
    form = ProfileForm(request.POST or None, request.FILES or None, instance=profile)
    previewing = request.method == "POST" and "preview" in request.POST

    if request.method == "POST" and not previewing and form.is_valid():
        obj = form.save(commit=False)
        obj.user = request.user
        obj.save()
        form.save_m2m()
        form.add_new_skills(obj)
        return redirect("core:home" if is_new else "accounts:profile")

    preview_skills = []
    if previewing and form.is_valid():
        preview_skills = list(dict.fromkeys(
            [s.name for s in form.cleaned_data["skills"]] + form.cleaned_data["skill_baru"]
        ))

    return render(request, "accounts/profile_form.html", {
        "form": form,
        "is_new": is_new,
        "previewing": previewing,
        "preview_skills": preview_skills,
        "new_photo": "foto" in request.FILES,
    })


def _completeness(profile):
    """Daftar kelengkapan profil: [(label, sudah_terisi)]."""
    return [
        ("Photo", bool(profile.foto)),
        ("Display name", bool(profile.nama_lengkap)),
        ("Social media", bool(profile.handle)),
        ("Major", bool(profile.jurusan)),
        ("Class of", bool(profile.angkatan)),
        ("Bio", bool(profile.bio)),
        ("Links", bool(profile.github or profile.linkedin or profile.portfolio)),
        ("Skills", profile.skills.exists()),
        ("Looking for", bool(profile.looking_for)),
    ]


def _detail_context(profile, achievement_form=None):
    achievements = profile.achievements.all()
    checklist = _completeness(profile)
    return {
        "profile": profile,
        "pct": int(100 * sum(done for _, done in checklist) / len(checklist)),
        "missing": [label for label, done in checklist if not done],
        "achievements": achievements,
        "contests_count": achievements.count(),
        "podiums_count": achievements.filter(peringkat__in=Achievement.PODIUM).count(),
        "teams_count": 0,  # TODO(teams): isi dari app teams kalau sudah jadi
        "achievement_form": achievement_form or AchievementForm(),
    }


@login_required
def profile_detail(request):
    profile = getattr(request.user, "profile", None)
    if profile is None:
        return redirect("accounts:profile_edit")
    return render(request, "accounts/profile_detail.html", _detail_context(profile))


@login_required
@require_POST
def achievement_add(request):
    profile = getattr(request.user, "profile", None)
    if profile is None:
        return redirect("accounts:profile_edit")
    form = AchievementForm(request.POST)
    if form.is_valid():
        obj = form.save(commit=False)
        obj.profile = profile
        obj.save()
        return redirect("accounts:profile")
    return render(request, "accounts/profile_detail.html", _detail_context(profile, form))


@login_required
@require_POST
def achievement_delete(request, pk):
    obj = get_object_or_404(Achievement, pk=pk, profile__user=request.user)
    obj.delete()
    return redirect("accounts:profile")
