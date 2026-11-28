from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST


@login_required
def notification_list(request):
    items = request.user.notifications.all()[:50]
    return render(request, "notifications/list.html", {"items": items})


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
    return redirect("notifications:list")
