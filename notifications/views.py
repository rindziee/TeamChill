from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

# tipe notifikasi (models.Notification.Type) -> kategori tab
CATEGORY = {
    "like": "match",
    "match": "match",
    "join_request": "team",
    "join_accepted": "team",
    "join_rejected": "team",
    "message": "chat",
    "deadline": "sys",
    "other": "sys",
}
# kategori -> (warna, ikon)
STYLE = {
    "match": ("#ffd27a", "♥"),
    "team": ("#6fe0ff", "▲"),
    "chat": ("#7dffb0", "✉"),
    "sys": ("#b08aff", "★"),
}
TABS = [("all", "ALL"), ("match", "MATCHES"), ("team", "TEAM"), ("chat", "CHAT"), ("sys", "SYSTEM")]
TAB_KEYS = [key for key, _ in TABS]
SETTINGS = [
    ("match", "New matches"),
    ("team", "Team requests"),
    ("chat", "Chat messages"),
    ("sys", "Deadline reminders"),
]


def _short(delta):
    """timedelta -> 'now', '5m', '3h', '2d'."""
    minutes = int(delta.total_seconds() // 60)
    if minutes < 1:
        return "now"
    if minutes < 60:
        return f"{minutes}m"
    hours = minutes // 60
    if hours < 24:
        return f"{hours}h"
    return f"{hours // 24}d"


def _list_url(request):
    """Balik ke halaman daftar, tab yang sedang dibuka tetap dipertahankan."""
    tab = request.POST.get("tab", "all")
    url = reverse("notifications:list")
    return f"{url}?tab={tab}" if tab in TAB_KEYS and tab != "all" else url


@login_required
def notification_list(request):
    tab = request.GET.get("tab", "all")
    if tab not in TAB_KEYS:
        tab = "all"
    muted = set(request.session.get("notif_muted", []))

    now = timezone.now()
    today_start = timezone.localtime(now).replace(hour=0, minute=0, second=0, microsecond=0)

    everything = list(request.user.notifications.all()[:50])
    for n in everything:
        n.category = CATEGORY.get(n.type, "sys")
        n.color, n.icon = STYLE[n.category]
        n.ago = _short(now - n.created_at)
        n.group = "TODAY" if n.created_at >= today_start else "EARLIER"

    active = [n for n in everything if n.category not in muted]  # yang tidak di-mute
    items = [n for n in active if tab == "all" or n.category == tab]
    unread = [n for n in active if not n.is_read]

    return render(request, "notifications/list.html", {
        "items": items,
        "tab": tab,
        "tabs": [{"key": k, "label": label, "active": k == tab} for k, label in TABS],
        "alert_settings": [{"key": k, "label": label, "on": k not in muted} for k, label in SETTINGS],
        "unread": len(unread),
        "pending": sum(1 for n in unread if n.type == "join_request"),
        "total": len(everything),
    })


@login_required
def open_notification(request, pk):
    notif = get_object_or_404(request.user.notifications, pk=pk)
    notif.is_read = True
    notif.save(update_fields=["is_read"])
    return redirect(notif.url or "notifications:list")


@login_required
@require_POST
def mark_all_read(request):
    request.user.notifications.filter(is_read=False).update(is_read=True)
    messages.success(request, "ALL MARKED READ")
    return redirect(_list_url(request))


@login_required
@require_POST
def delete_notification(request, pk):
    notif = get_object_or_404(request.user.notifications, pk=pk)
    notif.delete()
    messages.success(request, "DISMISSED")
    return redirect(_list_url(request))


@login_required
@require_POST
def toggle_setting(request, key):
    """Mute / unmute satu kategori notifikasi (disimpan di session selama user login)."""
    if key not in STYLE:
        raise Http404
    muted = set(request.session.get("notif_muted", []))
    if key in muted:
        muted.discard(key)
        messages.success(request, "ALERTS ON")
    else:
        muted.add(key)
        messages.success(request, "ALERTS MUTED")
    request.session["notif_muted"] = sorted(muted)
    return redirect(_list_url(request))
