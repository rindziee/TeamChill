from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from .forms import ProfileForm


@login_required
def profile_edit(request):
    profile = getattr(request.user, "profile", None)  # None kalau belum punya
    form = ProfileForm(request.POST or None, request.FILES or None, instance=profile)
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        obj.user = request.user
        obj.save()
        form.save_m2m()
        return redirect("core:home")
    return render(request, "accounts/profile_form.html", {"form": form})


# TODO(accounts): profile_detail (lihat profil orang lain), portfolio & achievement CRUD
