from .models import Profile


def profile_status(request):
    user = request.user
    return {"has_profile": user.is_authenticated and Profile.objects.filter(user=user).exists()}