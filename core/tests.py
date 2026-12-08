from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from accounts.models import Profile
from chat.models import Conversation
from competitions.models import Competition
from notifications.models import Notification
from teams import services as team_services
from teams.models import JoinRequest

User = get_user_model()


class HomeSyncTests(TestCase):
    def setUp(self):
        self.comp = Competition.objects.create(name="UI/UX Challenge", slug="uiux", is_approved=True)
        self.me = self._user("me")
        self.leader = self._user("leader")
        self.client.force_login(self.me)

    def _user(self, name):
        u = User.objects.create_user(username=name, password="x")
        Profile.objects.create(user=u, nama_lengkap=name.title(), jurusan="Ilkom", angkatan=2024)
        return u

    def test_select_competition_syncs_discover_and_teams(self):
        resp = self.client.post(reverse("competitions:select"), {"competition": self.comp.pk})
        self.assertRedirects(resp, reverse("core:home"))
        self.assertEqual(self.client.session["active_competition_id"], self.comp.pk)
        self.assertEqual(self.client.get(reverse("matching:swipe")).context["active"], self.comp)
        self.assertEqual(self.client.get(reverse("teams:list")).context["active"], self.comp)
        # nilai sampah gak bikin 500
        self.assertEqual(self.client.post(reverse("competitions:select"), {"competition": "abc"}).status_code, 302)

    def test_home_shows_real_team_and_request_flow(self):
        team = team_services.create_team(self.leader, self.comp, "Team Beta", max_members=3)
        jr = team_services.request_join(team, self.me, "boleh gabung?")
        self.assertTrue(Notification.objects.filter(recipient=self.leader, type="join_request").exists())

        leader_client = self.client_class()
        leader_client.force_login(self.leader)
        self.assertIn("JOIN REQUEST", leader_client.get(reverse("core:home")).content.decode())

        team_services.accept_request(jr, self.leader)
        self.assertEqual(jr.__class__.objects.get(pk=jr.pk).status, JoinRequest.Status.ACCEPTED)
        conv = Conversation.objects.get(team_id=team.pk)
        self.assertTrue(conv.participants.filter(user=self.me).exists())
        note = Notification.objects.get(recipient=self.me, type="join_accepted")
        self.assertEqual(note.url, f"{reverse('chat:inbox')}?room={conv.pk}")

        resp = self.client.get(reverse("core:home"))
        self.assertEqual(resp.context["team_count"], 1)
        self.assertEqual(resp.context["team"]["chat_url"], note.url)
        self.assertContains(resp, "TEAM BETA")

    def test_open_to_team_toggle_persists(self):
        self.assertEqual(self.client.post(reverse("core:toggle_open")).json(), {"open": False})
        self.assertEqual(Profile.objects.get(user=self.me).status, "in_team")
        self.assertEqual(self.client.post(reverse("core:toggle_open")).json(), {"open": True})
        self.assertEqual(Profile.objects.get(user=self.me).status, "looking")

    def test_notification_list_has_titles(self):
        Notification.objects.create(recipient=self.me, type="match", message="Kamu match!")
        self.assertContains(self.client.get(reverse("notifications:list")), "Match baru")
