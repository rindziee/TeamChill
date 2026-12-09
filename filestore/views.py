from django.http import Http404, HttpResponse

from .models import StoredFile


def serve(request, name):
    """Sajikan file dari database di /media/<name> (cuma gambar)."""
    row = StoredFile.objects.filter(name=name).first()
    if row is None or not row.content_type.startswith("image/"):
        raise Http404
    response = HttpResponse(bytes(row.data), content_type=row.content_type)
    response["Cache-Control"] = "public, max-age=3600"
    response["X-Content-Type-Options"] = "nosniff"
    return response
