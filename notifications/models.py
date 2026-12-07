from django.conf import settings
from django.db import models


class Notification(models.Model):
    class Type(models.TextChoices):
        LIKE = "like", "Ada yang like kamu"
        MATCH = "match", "Match baru"
        JOIN_REQUEST = "join_request", "Request join tim"
        JOIN_ACCEPTED = "join_accepted", "Request join diterima"
        JOIN_REJECTED = "join_rejected", "Request join ditolak"
        MESSAGE = "message", "Pesan baru"
        DEADLINE = "deadline", "Pengingat deadline"
        OTHER = "other", "Lainnya"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    type = models.CharField(max_length=20, choices=Type.choices, default=Type.OTHER)
    message = models.CharField(max_length=255)
    url = models.CharField(max_length=255, blank=True)  # tujuan kalau notif diklik
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.recipient} - {self.type}"
    
class NotificationPreference(models.Model):
    """Kategori notifikasi yang di-mute user (match / team / chat / sys)."""
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notification_pref"
    )
    muted = models.JSONField(default=list, blank=True)