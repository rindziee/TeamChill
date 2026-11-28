def unread(request):
    """Jumlah notif belum dibaca -> `unread_notifications` (buat badge di navbar)."""
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated:
        return {"unread_notifications": user.notifications.filter(is_read=False).count()}
    return {}
