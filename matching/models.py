from django.conf import settings
from django.db import models


class PartnerSearch(models.Model):
    """'Gua lagi nyari partner buat lomba X, yang bisa Y'. Sumber kartu di Discover."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="partner_searches")
    competition = models.ForeignKey("competitions.Competition", on_delete=models.CASCADE, related_name="partner_searches")
    skills_wanted = models.ManyToManyField("accounts.Skill", blank=True, related_name="+")
    note = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "competition"], name="uniq_partnersearch_user_competition")
        ]

    def __str__(self):
        return f"{self.user} -> {self.competition}"


# TODO(matching):
#   Swipe(from_user, to_user, competition, liked: bool, created_at) -> unique (from_user, to_user, competition)
#   Match(user_a, user_b, competition, created_at) -> dibuat kalau dua2nya like; panggil notifications.services.notify
