import json

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from accounts.models import Profile
from chat.models import Conversation
from competitions.models import Competition
from notifications.models import Notification

from . import services
from .models import Match, PartnerSearch

User = get_user_model()


class MatchingSyncTests(TestCase):
    def setUp(self):
        self.comp = Competition.objects.create(name="Hackathon", slug="hack", is_approved=True)
        self.a, self.b = (self._user(n) for n in ("a", "b"))
        for u in (self.a, self.b):
            PartnerSearch.objects.create(user=u, competition=self.comp)

    def _user(self, name):
        u = User.objects.create_user(username=name, password="x")
        Profile.objects.create(user=u, nama_lengkap=name.upper(), jurusan="Ilkom", angkatan=2024)
        return u

    def swipe(self, client, to, liked=True):
        return client.post(
            reverse("matching:api_swipe"),
            json.dumps({"to_user": to.pk, "liked": liked, "competition": self.comp.pk}),
            content_type="application/json",
        )

    def test_mutual_like_opens_dm_and_notifies_with_room_url(self):
        ca, cb = self.client_class(), self.client_class()
        ca.force_login(self.a)
        cb.force_login(self.b)
        self.assertFalse(self.swipe(ca, self.b).json()["matched"])
        data = self.swipe(cb, self.a).json()
        self.assertTrue(data["matched"])

        conv = Conversation.objects.get(type=Conversation.Type.DM)
        self.assertEqual(data["match"]["room_id"], conv.pk)
        self.assertEqual(data["match"]["chat_url"], f"{reverse('chat:inbox')}?room={conv.pk}")
        # kedua orang masuk DM & ada pesan pembuka, jadi ruang gak kosong
        self.assertEqual(conv.participants.count(), 2)
        self.assertTrue(conv.messages.exists())
        # notif match mengarah langsung ke ruang chat itu
        urls = set(Notification.objects.filter(type=Notification.Type.MATCH).values_list("url", flat=True))
        self.assertEqual(urls, {data["match"]["chat_url"]})

    def test_match_strip_links_to_the_dm_room(self):
        ca = self.client_class()
        ca.force_login(self.a)
        Match.objects.create(user_a=self.a, user_b=self.b, competition=self.comp)  # match lama, belum ada DM
        item = services.matches_for(self.a)[0]
        self.assertTrue(Conversation.objects.filter(pk=item["room_id"]).exists())
        self.assertIn(f"?room={item['room_id']}", ca.get(reverse("matching:swipe")).content.decode())

    def test_first_like_sends_one_like_notification(self):
        ca = self.client_class()
        ca.force_login(self.a)
        self.swipe(ca, self.b)
        self.swipe(ca, self.b)
        likes = Notification.objects.filter(recipient=self.b, type=Notification.Type.LIKE)
        self.assertEqual(likes.count(), 1)

    def test_resting_users_are_hidden_and_focus_goes_first(self):
        c = self._user("c")
        PartnerSearch.objects.create(user=c, competition=self.comp)
        self.assertEqual({x["id"] for x in services.cards_for(self.a)}, {self.b.pk, c.pk})
        self.assertEqual(services.cards_for(self.a, focus_id=c.pk)[0]["id"], c.pk)
        Profile.objects.filter(user=c).update(status="in_team")
        self.assertEqual([x["id"] for x in services.cards_for(self.a)], [self.b.pk])
