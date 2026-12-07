from .prefs import get_muted, types_in


def unread(request):
    """Jumlah notif belum dibaca -> `unread_notifications` (buat badge di navbar).

    Kategori yang di-mute user tidak ikut dihitung, sama seperti di halaman Notifications.
    """
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated:
        qs = user.notifications.filter(is_read=False)
        muted = get_muted(user)
        if muted:
            qs = qs.exclude(type__in=types_in(muted))
        return {"unread_notifications": qs.count()}
    return {}
