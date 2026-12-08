from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Notification

NO_PROFILE_GATE = [m for m in settings.MIDDLEWARE if not m.startswith("accounts.")]


@override_settings(REQUIRE_PROFILE=False, MIDDLEWARE=NO_PROFILE_GATE)
class UnreadFilterTests(TestCase):
    def setUp(self):
        self.alice = get_user_model().objects.create_user("alice", password="x")
        self.client.force_login(self.alice)
        Notification.objects.create(recipient=self.alice, type="match", message="new match", is_read=False)
        Notification.objects.create(recipient=self.alice, type="match", message="old match", is_read=True)
        Notification.objects.create(recipient=self.alice, type="message", message="new chat", is_read=False)
        self.url = reverse("notifications:list")

    def messages(self, res):
        return sorted(n.message for n in res.context["items"])

    def test_default_shows_read_and_unread(self):
        res = self.client.get(self.url)
        self.assertEqual(self.messages(res), ["new chat", "new match", "old match"])
        self.assertFalse(res.context["only_unread"])

    def test_unread_only_hides_read_notifications(self):
        res = self.client.get(self.url, {"unread": "1"})
        self.assertEqual(self.messages(res), ["new chat", "new match"])
        self.assertTrue(res.context["only_unread"])

    def test_unread_filter_works_together_with_tab(self):
        res = self.client.get(self.url, {"unread": "1", "tab": "match"})
        self.assertEqual(self.messages(res), ["new match"])
