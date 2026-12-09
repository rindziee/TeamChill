from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("core.urls")),
    path("accounts/", include("accounts.urls")),
    path("discover/", include("matching.urls")),
    path("teams/", include("teams.urls")),
    path("chat/", include("chat.urls")),
    path("competitions/", include("competitions.urls")),
    path("notifications/", include("notifications.urls")),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

from filestore.views import serve as serve_media
if getattr(settings, "USE_DB_MEDIA", False):
    urlpatterns.insert(0, path("media/<path:name>", serve_media, name="media"))