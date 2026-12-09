import mimetypes
from urllib.parse import quote

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import Storage

from .models import StoredFile


class DatabaseStorage(Storage):
    """Storage Django yang nyimpen file di tabel `StoredFile` (Neon/Postgres).

    Dipakai lewat settings.STORAGES["default"], jadi ImageField `Profile.foto` dan semua
    `profile.foto.url` di aplikasi jalan seperti biasa. Foto sudah diperkecil (<= 800px) sebelum
    sampai sini, jadi ukurannya kecil.
    """

    def _open(self, name, mode="rb"):
        row = StoredFile.objects.get(name=name)
        return ContentFile(bytes(row.data), name=name)

    def _save(self, name, content):
        content.seek(0)
        data = content.read()
        content_type = getattr(content, "content_type", None) or mimetypes.guess_type(name)[0]
        StoredFile.objects.update_or_create(
            name=name,
            defaults={
                "data": data,
                "size": len(data),
                "content_type": content_type or "application/octet-stream",
            },
        )
        return name

    def exists(self, name):
        return StoredFile.objects.filter(name=name).exists()

    def delete(self, name):
        StoredFile.objects.filter(name=name).delete()

    def size(self, name):
        return StoredFile.objects.values_list("size", flat=True).get(name=name)

    def url(self, name):
        return settings.MEDIA_URL + quote(name)
