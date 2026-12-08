from django.conf import settings
from django.db import models


class Team(models.Model):
    """Tim untuk satu lomba. Slot tampil sebagai `slots_taken` / `max_members`."""
    nama = models.CharField(max_length=120)
    competition = models.ForeignKey("competitions.Competition", on_delete=models.CASCADE, related_name="teams")
    deskripsi = models.TextField(blank=True)
    max_members = models.PositiveSmallIntegerField(default=4)
    leader = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="led_teams")
    skills_wanted = models.ManyToManyField("accounts.Skill", blank=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.nama

    @property
    def slots_taken(self):
        return len(self.members.all())

    @property
    def is_full(self):
        return self.slots_taken >= self.max_members

    @property
    def slots(self):
        """List bool sepanjang max_members: True = terisi."""
        taken = self.slots_taken
        return [i < taken for i in range(self.max_members)]

    def is_member(self, user):
        return self.members.filter(user=user).exists()


class TeamMember(models.Model):
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="team_memberships")
    role = models.CharField(max_length=60, blank=True)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["joined_at", "id"]
        constraints = [
            models.UniqueConstraint(fields=["team", "user"], name="uniq_team_member")
        ]

    def __str__(self):
        return f"{self.user} @ {self.team}"


class JoinRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Menunggu"
        ACCEPTED = "accepted", "Diterima"
        REJECTED = "rejected", "Ditolak"

    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="join_requests")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="team_join_requests")
    pesan = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["team", "user"], name="uniq_join_request")
        ]

    def __str__(self):
        return f"{self.user} -> {self.team} ({self.status})"
