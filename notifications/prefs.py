"""Pengaturan alert per user + pemetaan tipe notifikasi -> kategori tab."""
from .models import NotificationPreference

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
CATEGORIES = ["match", "team", "chat", "sys"]


def types_in(categories):
    """Daftar tipe notifikasi yang masuk ke kategori-kategori tersebut."""
    return [t for t, c in CATEGORY.items() if c in categories]


def get_muted(user):
    pref = NotificationPreference.objects.filter(user=user).first()
    return set(pref.muted) & set(CATEGORIES) if pref else set()


def set_muted(user, muted):
    NotificationPreference.objects.update_or_create(
        user=user, defaults={"muted": sorted(set(muted) & set(CATEGORIES))}
    )
