import io

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from PIL import Image

from accounts.forms import ProfileForm
from accounts.models import Profile

from .models import StoredFile
from .storage import DatabaseStorage
from .views import serve

DB_STORAGES = {
    "default": {"BACKEND": "filestore.storage.DatabaseStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}


def png_bytes(size=(40, 40)):
    buf = io.BytesIO()
    Image.new("RGB", size, (20, 120, 220)).save(buf, "PNG")
    return buf.getvalue()


class DatabaseStorageTests(TestCase):
    def test_save_open_exists_url_delete(self):
        st = DatabaseStorage()
        name = st.save("profiles/a.png", ContentFile(png_bytes()))
        self.assertEqual(name, "profiles/a.png")
        self.assertTrue(st.exists(name))
        self.assertEqual(st.open(name).read(), png_bytes())
        self.assertEqual(st.size(name), len(png_bytes()))
        self.assertEqual(st.url(name), "/media/profiles/a.png")
        st.delete(name)
        self.assertFalse(st.exists(name))

    def test_same_name_gets_a_new_unique_name(self):
        st = DatabaseStorage()
        first = st.save("profiles/a.png", ContentFile(b"1"))
        second = st.save("profiles/a.png", ContentFile(b"2"))
        self.assertNotEqual(first, second)
        self.assertEqual(StoredFile.objects.count(), 2)

    def test_serve_view_returns_image_and_404s_otherwise(self):
        StoredFile.objects.create(name="profiles/a.png", data=png_bytes(), content_type="image/png")
        StoredFile.objects.create(name="profiles/x.html", data=b"<script>", content_type="text/html")
        rf = RequestFactory()
        resp = serve(rf.get("/media/profiles/a.png"), "profiles/a.png")
        self.assertEqual((resp.status_code, resp["Content-Type"]), (200, "image/png"))
        self.assertEqual(resp.content, png_bytes())
        from django.http import Http404

        with self.assertRaises(Http404):
            serve(rf.get("/x"), "profiles/x.html")  # bukan gambar
        with self.assertRaises(Http404):
            serve(rf.get("/x"), "profiles/nope.png")


@override_settings(STORAGES=DB_STORAGES)
class ProfilePhotoOnDatabaseTests(TestCase):
    def test_uploading_profile_photo_stores_it_in_the_database(self):
        user = get_user_model().objects.create_user(username="u", password="x")
        form_fields = ProfileForm().fields
        data = dict(
            nama_lengkap="U", handle="u", angkatan=2024, status="looking", jam_per_minggu=4, bio="",
            jurusan=[v for v, _ in form_fields["jurusan"].choices if v][0],
            foto=SimpleUploadedFile("me.png", png_bytes((1600, 1200)), content_type="image/png"),
        )
        self.client.force_login(user)
        self.client.post(reverse("accounts:profile_edit"), data)
        profile = Profile.objects.get(user=user)
        self.assertTrue(profile.foto)
        row = StoredFile.objects.get(name=profile.foto.name)
        self.assertEqual(row.content_type, "image/png")
        self.assertLessEqual(max(Image.open(io.BytesIO(bytes(row.data))).size), 800)  # sudah diperkecil
        self.assertEqual(profile.foto.url, "/media/" + profile.foto.name)

        # hapus foto -> baris di database ikut hilang
        profile.foto.delete(save=True)
        self.assertFalse(StoredFile.objects.filter(pk=row.pk).exists())
