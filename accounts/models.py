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
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    nama_lengkap = models.CharField(max_length=120)
    fakultas = models.CharField(max_length=100)
    jurusan = models.CharField(max_length=100)
    angkatan = models.PositiveSmallIntegerField()
    bio = models.TextField(blank=True)
    foto = models.ImageField(upload_to="profiles/", blank=True)
    skills = models.ManyToManyField(Skill, blank=True, related_name="profiles")

    def __str__(self):
        return self.nama_lengkap


# TODO(accounts): Portfolio(profile, judul, deskripsi, link)
# TODO(accounts): Achievement(profile, nama_lomba, peringkat, tahun, bukti_link)
# TODO(accounts): isi fakultas/jurusan/angkatan otomatis dari atribut SSO kalau tersedia
