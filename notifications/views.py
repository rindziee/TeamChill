from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.core.paginator import Paginator
from django.utils.http import url_has_allowed_host_and_scheme

from .prefs import CATEGORY, get_muted, set_muted, types_in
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
    muted = get_muted(request.user)

    now = timezone.now()
    today_start = timezone.localtime(now).replace(hour=0, minute=0, second=0, microsecond=0)

    qs = request.user.notifications.order_by("-created_at")
    if muted:
        qs = qs.exclude(type__in=types_in(muted))
    unread_qs = qs.filter(is_read=False)
    tab_qs = qs if tab == "all" else qs.filter(type__in=types_in({tab}))
    only_unread = request.GET.get("unread") == "1"
    if only_unread:
        tab_qs = tab_qs.filter(is_read=False)

    page = Paginator(tab_qs, 20).get_page(request.GET.get("page"))
    items = list(page.object_list)
    for n in items:
        n.title = n.get_type_display()
        n.category = CATEGORY.get(n.type, "sys")
        n.color, n.icon = STYLE[n.category]
        n.ago = _short(now - n.created_at)
        n.group = "TODAY" if n.created_at >= today_start else "EARLIER"

    return render(request, "notifications/list.html", {
        "items": items,
        "page_obj": page,
        "tab": tab,
        "only_unread": only_unread,
        "tabs": [{"key": k, "label": label, "active": k == tab} for k, label in TABS],
        "alert_settings": [{"key": k, "label": label, "on": k not in muted} for k, label in SETTINGS],
        "unread": unread_qs.count(),
        "pending": unread_qs.filter(type="join_request").count(),
        "total": request.user.notifications.count(),
    })

@login_required
def open_notification(request, pk):
    notif = get_object_or_404(request.user.notifications, pk=pk)
    notif.is_read = True
    notif.save(update_fields=["is_read"])

    target = notif.url
    if not target or not url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        target = reverse("notifications:list")
    return redirect(target)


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
    """Mute / unmute satu kategori notifikasi (disimpan per user di database)."""
    if key not in STYLE:
        raise Http404
    muted = get_muted(request.user)
    if key in muted:
        muted.discard(key)
        messages.success(request, "ALERTS ON")
    else:
        muted.add(key)
        messages.success(request, "ALERTS MUTED")
    set_muted(request.user, muted)
    return redirect(_list_url(request))

@login_required
@require_POST
def clear_read(request):
    """Hapus semua notifikasi yang sudah dibaca milik user ini."""
    deleted, _ = request.user.notifications.filter(is_read=True).delete()
    messages.success(request, f"{deleted} READ CLEARED" if deleted else "NOTHING TO CLEAR")
    return redirect(_list_url(request))
