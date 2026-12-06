from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.http import HttpResponse
from django.urls import reverse
from django.conf import settings

import requests
import xml.etree.ElementTree as ET

from urllib.parse import urlencode
from .forms import ProfileForm

from django.contrib.auth import login
from django.contrib.auth import get_user_model

@login_required
def profile_edit(request):
    profile = getattr(request.user, "profile", None)  # None kalau belum punya
    form = ProfileForm(request.POST or None, request.FILES or None, instance=profile)
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        obj.user = request.user
        obj.save()
        form.save_m2m()
        return redirect("accounts:profile") 
    return render(request, "accounts/profile_form.html", {"form": form})

# ini buat ngambil sso
RAW_TICKET_TEST = True  # True = tampilkan tiket mentah buat tes curl, False = login normal

def sso_login(request):
    ticket = request.GET.get("ticket")
    service = request.build_absolute_uri(reverse("accounts:login"))
    if ticket:
        response = requests.get(
            settings.SSO_SERVER_URL.rstrip("/") + "/serviceValidate",
            params={"ticket": ticket, "service": service},
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=10,
        )
        print("BODY:", response.text)
        root = ET.fromstring(response.content)
        ns = {"cas": "http://www.yale.edu/tp/cas"}
        username = root.findtext("cas:authenticationSuccess/cas:user", namespaces=ns)
        if username is None:
            login_url = settings.SSO_SERVER_URL.rstrip("/") + "/login?" + urlencode({"service": service})
            if not request.session.get("sso_retry"):
                request.session["sso_retry"] = True
                return redirect(login_url)
            request.session.pop("sso_retry", None)
            return HttpResponse("Login SSO gagal", status=401)
        request.session.pop("sso_retry", None)
        User = get_user_model()
        user, created = User.objects.get_or_create(username=username)
        login(request, user)
        return redirect("core:home")
    return redirect(settings.SSO_SERVER_URL.rstrip("/") + "/login?" + urlencode({"service": service}))

# TODO(accounts): profile_detail (lihat profil orang lain), portfolio & achievement CRUD
@login_required
def profile_detail(request):
    profile = getattr(request.user, "profile", None)
    if profile is None:  # belum isi profil
        return redirect("accounts:profile_edit")
    return render(request, "accounts/profile_detail.html", {"profile": profile}) 