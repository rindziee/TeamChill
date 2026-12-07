from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Notification, NotificationPreference

# Tes ini fokus ke notifikasi, jadi middleware milik app accounts (yang memaksa user
# tanpa profil ke halaman isi profil) dimatikan selama tes.
NO_PROFILE_GATE = [m for m in settings.MIDDLEWARE if not m.startswith("accounts.")]


@override_settings(REQUIRE_PROFILE=False, MIDDLEWARE=NO_PROFILE_GATE)
class NotificationTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.alice = User.objects.create_user("alice", password="x")
        self.bob = User.objects.create_user("bob", password="x")
        self.client.force_login(self.alice)

    def make(self, user, **kw):
        data = {"recipient": user, "type": "match", "message": "hi"}
        data.update(kw)
        return Notification.objects.create(**data)

    def test_list_shows_only_own_notifications(self):
        self.make(self.alice, message="for alice")
        self.make(self.bob, message="for bob")
        res = self.client.get(reverse("notifications:list"))
        messages = [n.message for n in res.context["items"]]
        self.assertEqual(messages, ["for alice"])

    def test_cannot_delete_someone_elses_notification(self):
        other = self.make(self.bob)
        res = self.client.post(reverse("notifications:delete", args=[other.pk]))
        self.assertEqual(res.status_code, 404)
        self.assertTrue(Notification.objects.filter(pk=other.pk).exists())

    def test_delete_own_notification(self):
        mine = self.make(self.alice)
        self.client.post(reverse("notifications:delete", args=[mine.pk]))
        self.assertFalse(Notification.objects.filter(pk=mine.pk).exists())

    def test_open_marks_read_and_redirects_to_internal_url(self):
        n = self.make(self.alice, url="/home/")
        res = self.client.get(reverse("notifications:open", args=[n.pk]))
        n.refresh_from_db()
        self.assertTrue(n.is_read)
        self.assertEqual(res.status_code, 302)
        self.assertEqual(res["Location"], "/home/")

    def test_open_does_not_redirect_to_external_site(self):
        n = self.make(self.alice, url="https://evil.example.com/phish")
        res = self.client.get(reverse("notifications:open", args=[n.pk]))
        self.assertEqual(res["Location"], reverse("notifications:list"))

    def test_mark_all_read(self):
        self.make(self.alice)
        self.make(self.alice)
        self.client.post(reverse("notifications:read_all"))
        self.assertEqual(self.alice.notifications.filter(is_read=False).count(), 0)

    def test_summary_counts_come_from_database_not_from_the_page(self):
        for _ in range(25):
            self.make(self.alice)
        res = self.client.get(reverse("notifications:list"))
        self.assertEqual(res.context["total"], 25)
        self.assertEqual(res.context["unread"], 25)
        self.assertEqual(len(res.context["items"]), 20)  # satu halaman
        res2 = self.client.get(reverse("notifications:list"), {"page": 2})
        self.assertEqual(len(res2.context["items"]), 5)

    def test_tab_filters_by_category(self):
        self.make(self.alice, type="match")
        self.make(self.alice, type="message")
        res = self.client.get(reverse("notifications:list"), {"tab": "chat"})
        self.assertEqual([n.type for n in res.context["items"]], ["message"])

    def test_muted_category_is_hidden_and_saved_per_user(self):
        self.make(self.alice, type="match")
        self.make(self.alice, type="message")
        self.client.post(reverse("notifications:toggle", args=["chat"]))
        self.assertEqual(NotificationPreference.objects.get(user=self.alice).muted, ["chat"])
        res = self.client.get(reverse("notifications:list"))
        self.assertEqual([n.type for n in res.context["items"]], ["match"])
        self.assertEqual(res.context["unread"], 1)
        # bob tidak terpengaruh
        self.assertFalse(NotificationPreference.objects.filter(user=self.bob).exists())

    def test_navbar_badge_ignores_muted_categories(self):
        self.make(self.alice, type="match")
        self.make(self.alice, type="message")
        self.client.post(reverse("notifications:toggle", args=["chat"]))
        res = self.client.get(reverse("notifications:list"))
        self.assertEqual(res.context["unread_notifications"], 1)

    def test_toggle_unknown_category_returns_404(self):
        res = self.client.post(reverse("notifications:toggle", args=["nope"]))
        self.assertEqual(res.status_code, 404)

    def test_pages_require_login(self):
        self.client.logout()
        res = self.client.get(reverse("notifications:list"))
        self.assertEqual(res.status_code, 302)
