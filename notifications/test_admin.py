from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Notification

NO_PROFILE_GATE = [m for m in settings.MIDDLEWARE if not m.startswith("accounts.")]


@override_settings(REQUIRE_PROFILE=False, MIDDLEWARE=NO_PROFILE_GATE)
class NotificationAdminTests(TestCase):
    def setUp(self):
        self.admin_user = get_user_model().objects.create_superuser("admin", "admin@example.com", "x")
        self.client.force_login(self.admin_user)
        self.url = reverse("admin:notifications_notification_changelist")

    def test_changelist_shortens_long_messages(self):
        Notification.objects.create(recipient=self.admin_user, type="match", message="x" * 100)
        res = self.client.get(self.url)
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "x" * 57 + "...")

    def test_mark_read_and_unread_actions(self):
        n = Notification.objects.create(recipient=self.admin_user, type="match", message="hi")
        self.client.post(self.url, {"action": "mark_read", "_selected_action": [n.pk]})
        n.refresh_from_db()
        self.assertTrue(n.is_read)
        self.client.post(self.url, {"action": "mark_unread", "_selected_action": [n.pk]})
        n.refresh_from_db()
        self.assertFalse(n.is_read)
