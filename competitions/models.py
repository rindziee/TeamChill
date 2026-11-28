from django.conf import settings
from django.db import models


class CompetitionQuerySet(models.QuerySet):
    def approved(self):
        return self.filter(is_approved=True)


class Competition(models.Model):
    name = models.CharField(max_length=150)
    slug = models.SlugField(unique=True)
    category = models.CharField(max_length=80, blank=True)
    organizer = models.CharField(max_length=120, blank=True)
    description = models.TextField(blank=True)
    url = models.URLField(blank=True)
    registration_deadline = models.DateField(null=True, blank=True)
    event_date = models.DateField(null=True, blank=True)
    min_team_size = models.PositiveSmallIntegerField(default=1)
    max_team_size = models.PositiveSmallIntegerField(default=4)
    # user boleh usul lomba baru, tampil ke publik setelah admin approve
    is_approved = models.BooleanField(default=False)
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    objects = CompetitionQuerySet.as_manager()

    class Meta:
        ordering = ["registration_deadline", "name"]

    def __str__(self):
        return self.name
