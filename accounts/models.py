from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Custom user. Jangan dihapus: AUTH_USER_MODEL sudah menunjuk ke sini."""
    pass


class Skill(models.Model):
    """Skill tag. Dipakai bareng: Profile, PartnerSearch (matching), Team (teams)."""
    name = models.CharField(max_length=50, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Profile(models.Model):
    STATUS_CHOICES = [
        ("looking", "Looking for a team"),
        ("open", "Open to offers"),
        ("in_team", "Already in a team"),
    ]
    JAM_CHOICES = [(2, "2 h"), (4, "4 h"), (6, "6 h"), (10, "10 h+")]

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    nama_lengkap = models.CharField(max_length=24)
    handle = models.CharField(max_length=16, blank=True)
    fakultas = models.CharField(max_length=100, blank=True)  # nggak ada di form, jadi dibuat opsional
    jurusan = models.CharField(max_length=100)
    angkatan = models.PositiveSmallIntegerField()
    bio = models.TextField(blank=True, max_length=160)
    foto = models.ImageField(upload_to="profiles/", blank=True)
    skills = models.ManyToManyField(Skill, blank=True, related_name="profiles")

    looking_for = models.JSONField(default=list, blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="looking")
    jam_per_minggu = models.PositiveSmallIntegerField(choices=JAM_CHOICES, default=6)

    github = models.URLField(blank=True)
    linkedin = models.URLField(blank=True)
    portfolio = models.URLField(blank=True)

    def __str__(self):
        return self.nama_lengkap

class Achievement(models.Model):
    PERINGKAT = [
        ("juara1", "Juara 1"),
        ("juara2", "Juara 2"),
        ("juara3", "Juara 3"),
        ("finalis", "Finalis"),
        ("peserta", "Peserta"),
    ]
    PODIUM = ("juara1", "juara2", "juara3")

    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name="achievements")
    nama_lomba = models.CharField(max_length=100)
    peringkat = models.CharField(max_length=10, choices=PERINGKAT, default="peserta")
    tahun = models.PositiveSmallIntegerField()
    tim = models.CharField(max_length=60, blank=True, help_text="Kosongkan kalau solo")
    bukti_link = models.URLField(blank=True)

    class Meta:
        ordering = ["-tahun", "-id"]

    def __str__(self):
        return f"{self.nama_lomba} ({self.tahun})"

# TODO(accounts): Portfolio(profile, judul, deskripsi, link)
# TODO(accounts): Achievement(profile, nama_lomba, peringkat, tahun, bukti_link)
# TODO(accounts): isi fakultas/jurusan/angkatan otomatis dari atribut SSO kalau tersedia