from django.db import models


class StoredFile(models.Model):
    """File upload (foto profil) yang disimpan di database, karena disk Vercel gak permanen."""

    name = models.CharField(max_length=255, unique=True)  # mis. "profiles/foto.png"
    data = models.BinaryField()
    content_type = models.CharField(max_length=100, default="application/octet-stream")
    size = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name
