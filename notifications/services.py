from .models import Notification


def notify(recipient, type, message, url=""):
    """Dipanggil dari app lain tiap ada event. Contoh:

        from notifications.services import notify
        from notifications.models import Notification
        notify(team.leader, Notification.Type.JOIN_REQUEST, f"{user} mau join {team}", url)
    """
    return Notification.objects.create(recipient=recipient, type=type, message=message, url=url)
