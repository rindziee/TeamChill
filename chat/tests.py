import json

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from competitions.models import Competition
from notifications.models import Notification

from . import services
from .models import Conversation, Message, MessageReaction, Participant

User = get_user_model()


class ChatTestCase(TestCase):
    def setUp(self):
        cache.clear()
        self.a = User.objects.create_user(username="a", password="x")
        self.b = User.objects.create_user(username="b", password="x")
        self.c = User.objects.create_user(username="c", password="x")

    # --- helpers ---
    def login(self, user):
        self.client.force_login(user)

    def post(self, url, data=None):
        return self.client.post(url, data=json.dumps({} if data is None else data), content_type="application/json")

    def rooms(self):
        return self.client.get(reverse("chat:api_rooms")).json()["rooms"]

    def messages(self, room_id, **params):
        return self.client.get(reverse("chat:api_messages", args=[room_id]), params)

    def send(self, room_id, text, **extra):
        return self.post(reverse("chat:api_send", args=[room_id]), {"text": text, **extra})


class NewUserTests(ChatTestCase):
    """User yang baru login SSO: belum punya tim / match -> semuanya kosong, bukan error."""

    def test_inbox_page_renders_for_new_user(self):
        self.login(self.a)
        self.assertEqual(self.client.get(reverse("chat:inbox")).status_code, 200)

    def test_empty_rooms_and_contacts(self):
        self.login(self.a)
        self.assertEqual(self.rooms(), [])
        self.assertEqual(self.client.get(reverse("chat:api_contacts")).json(), {"contacts": []})

    def test_api_returns_401_json_when_logged_out(self):
        resp = self.client.get(reverse("chat:api_rooms"))
        self.assertEqual(resp.status_code, 401)
        self.assertIn("error", resp.json())


class DirectMessageTests(ChatTestCase):
    def test_dm_unique_regardless_of_order(self):
        c1, created1 = services.get_or_create_dm(self.a, self.b)
        c2, created2 = services.get_or_create_dm(self.b, self.a)
        self.assertTrue(created1)
        self.assertFalse(created2)
        self.assertEqual(c1.pk, c2.pk)
        self.assertEqual(Conversation.objects.count(), 1)
        self.assertEqual(c1.participants.count(), 2)

    def test_cannot_dm_self(self):
        with self.assertRaises(services.ChatError):
            services.get_or_create_dm(self.a, self.a)

    def test_endpoint_blocks_strangers(self):
        self.login(self.a)
        resp = self.post(reverse("chat:api_dm"), {"username": "b"})
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(Conversation.objects.count(), 0)

    def test_endpoint_allows_teammates_and_is_idempotent(self):
        services.ensure_team_chat(1, "Tim", [self.a, self.b])
        self.login(self.a)
        r1 = self.post(reverse("chat:api_dm"), {"username": "b"})
        r2 = self.post(reverse("chat:api_dm"), {"username": "b"})
        self.assertEqual(r1.status_code, 200)
        self.assertTrue(r1.json()["created"])
        self.assertFalse(r2.json()["created"])
        self.assertEqual(r1.json()["room_id"], r2.json()["room_id"])

    @override_settings(CHAT_OPEN_DM=True)
    def test_open_dm_setting_allows_anyone(self):
        self.login(self.a)
        self.assertEqual(self.post(reverse("chat:api_dm"), {"username": "c"}).status_code, 200)

    def test_unknown_or_invalid_username(self):
        self.login(self.a)
        self.assertEqual(self.post(reverse("chat:api_dm"), {"username": "nope"}).status_code, 404)
        self.assertEqual(self.post(reverse("chat:api_dm"), {}).status_code, 400)

    def test_contacts_lists_teammates(self):
        services.ensure_team_chat(1, "Tim", [self.a, self.b])
        self.login(self.a)
        contacts = self.client.get(reverse("chat:api_contacts")).json()["contacts"]
        self.assertEqual([c["username"] for c in contacts], ["b"])
        self.assertEqual(contacts[0]["via"], "team")


class MessagingTests(ChatTestCase):
    def setUp(self):
        super().setUp()
        self.conv, _ = services.get_or_create_dm(self.a, self.b)

    def test_send_then_receive_and_unread_cycle(self):
        self.login(self.a)
        resp = self.send(self.conv.pk, "  halo  ")
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.json()["message"]["text"], "halo")
        self.assertTrue(resp.json()["message"]["mine"])
        self.assertEqual(self.rooms()[0]["unread"], 0)  # pesan sendiri bukan unread

        self.login(self.b)
        room = self.rooms()[0]
        self.assertEqual(room["unread"], 1)
        self.assertEqual(room["last"]["text"], "halo")
        self.assertFalse(room["last"]["mine"])
        self.assertEqual(room["kind"], "dm")
        self.assertEqual(room["name"], "a")  # nama DM = lawan bicara

        data = self.messages(self.conv.pk).json()
        self.assertEqual([m["text"] for m in data["messages"]], ["halo"])
        self.assertFalse(data["messages"][0]["mine"])
        self.assertEqual(self.rooms()[0]["unread"], 0)  # kebaca setelah dibuka

    def test_outsider_gets_404_and_sees_nothing(self):
        self.login(self.c)
        self.assertEqual(self.rooms(), [])
        self.assertEqual(self.messages(self.conv.pk).status_code, 404)
        self.assertEqual(self.send(self.conv.pk, "intip").status_code, 404)
        self.assertEqual(self.post(reverse("chat:api_typing", args=[self.conv.pk])).status_code, 404)

    def test_validation(self):
        self.login(self.a)
        self.assertEqual(self.send(self.conv.pk, "   ").status_code, 400)
        self.assertEqual(self.send(self.conv.pk, "x" * (services.MAX_TEXT + 1)).status_code, 400)
        self.assertEqual(self.send(self.conv.pk, "x" * services.MAX_TEXT).status_code, 201)
        self.assertEqual(self.send(self.conv.pk, 123).status_code, 400)
        bad_json = self.client.post(
            reverse("chat:api_send", args=[self.conv.pk]), data="bukan json", content_type="application/json"
        )
        self.assertEqual(bad_json.status_code, 400)

    def test_reply_to(self):
        self.login(self.a)
        first = self.send(self.conv.pk, "pertama").json()["message"]
        second = self.send(self.conv.pk, "balasan", reply_to=first["id"]).json()["message"]
        self.assertEqual(second["reply_to"]["id"], first["id"])
        self.assertEqual(second["reply_to"]["text"], "pertama")

    def test_reply_to_message_from_another_room_is_rejected(self):
        other, _ = services.get_or_create_dm(self.a, self.c)
        foreign = services.send_message(other, self.a, "di ruang lain")
        self.login(self.a)
        self.assertEqual(self.send(self.conv.pk, "x", reply_to=foreign.pk).status_code, 400)
        self.assertEqual(self.send(self.conv.pk, "x", reply_to="abc").status_code, 400)

    def test_poll_after_returns_only_newer_messages(self):
        m1 = services.send_message(self.conv, self.a, "satu")
        services.send_message(self.conv, self.a, "dua")
        self.login(self.b)
        data = self.messages(self.conv.pk, after=m1.pk).json()
        self.assertEqual([m["text"] for m in data["messages"]], ["dua"])
        self.assertIn(str(m1.pk), data["reactions"])  # status reaksi pesan lama ikut dikirim

    def test_pagination(self):
        Message.objects.bulk_create(
            [Message(conversation=self.conv, sender=self.a, text=f"m{i}") for i in range(60)]
        )
        self.login(self.b)
        page1 = self.messages(self.conv.pk).json()
        self.assertEqual(len(page1["messages"]), 50)
        self.assertTrue(page1["has_more"])
        self.assertEqual(page1["messages"][-1]["text"], "m59")  # urut lama -> baru
        older = self.messages(self.conv.pk, before=page1["messages"][0]["id"]).json()
        self.assertEqual(len(older["messages"]), 10)
        self.assertFalse(older["has_more"])

    def test_reactions_toggle(self):
        msg = services.send_message(self.conv, self.a, "lucu")
        url = reverse("chat:api_react", args=[msg.pk])
        self.login(self.b)
        self.assertEqual(self.post(url).json(), {"reacted": True, "count": 1})
        self.assertEqual(self.post(url).json(), {"reacted": False, "count": 0})
        self.assertEqual(MessageReaction.objects.count(), 0)

    def test_reactions_blocked_for_outsiders_and_system_messages(self):
        msg = services.send_message(self.conv, self.a, "rahasia")
        system = services.post_system(self.conv, "info")
        self.login(self.c)
        self.assertEqual(self.post(reverse("chat:api_react", args=[msg.pk])).status_code, 404)
        self.login(self.b)
        self.assertEqual(self.post(reverse("chat:api_react", args=[system.pk])).status_code, 400)

    def test_message_notification_is_coalesced_and_cleared_on_open(self):
        url = services.room_url(self.conv.pk)
        for text in ("1", "2", "3"):
            services.send_message(self.conv, self.a, text)
        notifs = Notification.objects.filter(recipient=self.b, type=Notification.Type.MESSAGE)
        self.assertEqual(notifs.count(), 1)  # gak spam per pesan
        self.assertEqual(notifs.first().url, url)
        self.assertFalse(Notification.objects.filter(recipient=self.a).exists())  # pengirim gak dinotif

        self.login(self.b)
        self.messages(self.conv.pk)
        self.assertEqual(notifs.filter(is_read=False).count(), 0)  # dibuka -> notif ikut kebaca

        services.send_message(self.conv, self.a, "4")
        self.assertEqual(notifs.filter(is_read=False).count(), 1)  # pesan baru -> notif baru

    def test_typing_indicator(self):
        self.login(self.b)
        self.assertEqual(self.post(reverse("chat:api_typing", args=[self.conv.pk])).status_code, 200)
        self.login(self.a)
        self.assertEqual(self.messages(self.conv.pk).json()["typing"], ["b"])
        self.login(self.b)
        self.assertEqual(self.messages(self.conv.pk).json()["typing"], [])  # diri sendiri gak keitung


class TeamChatServiceTests(ChatTestCase):
    def test_ensure_team_chat_is_idempotent(self):
        c1 = services.ensure_team_chat(7, "TEAM X", [self.a])
        c2 = services.ensure_team_chat(7, "TEAM X", [self.a, self.b])
        self.assertEqual(c1.pk, c2.pk)
        self.assertEqual(Conversation.objects.filter(team_id=7).count(), 1)
        self.assertEqual(c1.participants.count(), 2)
        self.assertEqual(Message.objects.filter(conversation=c1, text="Tim dibuat").count(), 1)

    def test_team_room_shape(self):
        comp = Competition.objects.create(name="Hackathon", slug="hack")
        services.ensure_team_chat(7, "TEAM X", [self.a, self.b], competition=comp)
        self.login(self.a)
        room = self.rooms()[0]
        self.assertEqual(room["kind"], "party")
        self.assertEqual(room["name"], "TEAM X")
        self.assertEqual(room["sub"], "Hackathon")
        self.assertEqual(room["team_id"], 7)
        self.assertEqual(sorted(m["username"] for m in room["members"]), ["a", "b"])
        self.assertEqual([m["username"] for m in room["members"] if m["me"]], ["a"])

    def test_join_and_leave_post_system_messages(self):
        conv = services.ensure_team_chat(7, "TEAM X", [self.a, self.b])
        services.send_message(conv, self.a, "riwayat lama")
        self.assertTrue(services.add_team_member(7, self.c))
        self.assertFalse(services.add_team_member(7, self.c))  # sudah anggota
        self.assertTrue(Message.objects.filter(conversation=conv, text="c bergabung").exists())

        self.login(self.c)
        self.assertEqual(self.rooms()[0]["unread"], 0)  # pendatang baru: riwayat lama bukan 'unread'

        self.assertTrue(services.remove_team_member(7, self.c))
        self.assertFalse(Participant.objects.filter(conversation=conv, user=self.c).exists())
        self.assertTrue(Message.objects.filter(conversation=conv, text="c keluar").exists())
        self.assertEqual(self.messages(conv.pk).status_code, 404)  # udah keluar -> gak bisa baca

    def test_team_helpers_ignore_unknown_team(self):
        self.assertFalse(services.add_team_member(999, self.a))
        self.assertFalse(services.remove_team_member(999, self.a))

    def test_group_message_notifies_other_members_only(self):
        conv = services.ensure_team_chat(7, "TEAM X", [self.a, self.b, self.c])
        services.send_message(conv, self.a, "halo tim")
        self.assertEqual(Notification.objects.filter(type=Notification.Type.MESSAGE).count(), 2)
        self.assertFalse(Notification.objects.filter(recipient=self.a).exists())
