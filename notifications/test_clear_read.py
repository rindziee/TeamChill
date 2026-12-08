from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Notification

NO_PROFILE_GATE = [m for m in settings.MIDDLEWARE if not m.startswith("accounts.")]


@override_settings(REQUIRE_PROFILE=False, MIDDLEWARE=NO_PROFILE_GATE)
class ClearReadTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.alice = User.objects.create_user("alice", password="x")
        self.bob = User.objects.create_user("bob", password="x")
        self.client.force_login(self.alice)
        self.url = reverse("notifications:clear_read")

    def make(self, user, **kw):
        data = {"recipient": user, "type": "match", "message": "hi"}
        data.update(kw)
        return Notification.objects.create(**data)

    def test_deletes_only_my_read_notifications(self):
        mine_read = self.make(self.alice, is_read=True)
        mine_unread = self.make(self.alice, is_read=False)
        bobs_read = self.make(self.bob, is_read=True)
        self.client.post(self.url)
        self.assertFalse(Notification.objects.filter(pk=mine_read.pk).exists())
        self.assertTrue(Notification.objects.filter(pk=mine_unread.pk).exists())
        self.assertTrue(Notification.objects.filter(pk=bobs_read.pk).exists())

    def test_get_is_not_allowed(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_requires_login(self):
        self.client.logout()
        self.assertEqual(self.client.post(self.url).status_code, 302)
