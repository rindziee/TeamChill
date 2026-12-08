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


class Swipe(models.Model):
    """Satu keputusan swipe (like/skip) dari_user ke to_user untuk satu lomba."""
    from_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="swipes_sent")
    to_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="swipes_received")
    competition = models.ForeignKey(
        "competitions.Competition", null=True, blank=True, on_delete=models.CASCADE, related_name="swipes"
    )
    liked = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["from_user", "to_user", "competition"], name="uniq_swipe_from_to_comp"
            )
        ]

    def __str__(self):
        return f"{self.from_user} -> {self.to_user} ({'like' if self.liked else 'skip'})"


class Match(models.Model):
    """Dua user yang saling like. `user_a` < `user_b` biar satu pasangan gak dobel."""
    user_a = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="matches_a")
    user_b = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="matches_b")
    competition = models.ForeignKey(
        "competitions.Competition", null=True, blank=True, on_delete=models.CASCADE, related_name="matches"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["user_a", "user_b", "competition"], name="uniq_match_pair_comp")
        ]

    def __str__(self):
        return f"match {self.user_a} <-> {self.user_b}"

    def other(self, user):
        return self.user_b if self.user_a_id == user.pk else self.user_a
