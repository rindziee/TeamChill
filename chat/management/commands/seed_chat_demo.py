"""Isi chat dengan data demo supaya bisa dites walau fitur Team / Discover belum jadi.

    python manage.py seed_chat_demo <username_kamu>     # bikin akun demo + 2 chat tim + 3 DM
    python manage.py seed_chat_demo --clear             # hapus semua data demo

<username_kamu> = username akun yang kamu pakai login (login SSO dulu sekali biar akunnya kebentuk).
Semua data demo pakai prefix `demo_` / `demo-` / team_id >= 900000, jadi aman dibersihin tanpa nyentuh data asli.
Menjalankan ulang = reset data demo ke kondisi awal.
"""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from accounts.models import Profile
from chat import services
from chat.models import Conversation
from competitions.models import Competition
from notifications.models import Notification

DEMO_USER_PREFIX = "demo_"
DEMO_SLUG = "demo-hackathon"
DEMO_TEAM_BASE = 900000

PEOPLE = [
    # username, nama, fakultas, jurusan, angkatan
    ("demo_bayu", "Bayu K.", "Fasilkom", "Ilmu Komputer", 2023),
    ("demo_sari", "Sari W.", "FEB", "Manajemen", 2022),
    ("demo_raka", "Raka D.", "FMIPA", "Statistika", 2022),
    ("demo_dina", "Dina A.", "FIB", "Desain Komunikasi Visual", 2023),
]


class Command(BaseCommand):
    help = "Bikin / hapus data demo untuk tes fitur chat."

    def add_arguments(self, parser):
        parser.add_argument("username", nargs="?", help="Username akun kamu (yang dipakai login)")
        parser.add_argument("--clear", action="store_true", help="Hapus data demo, jangan bikin baru")

    def handle(self, *args, **opts):
        User = get_user_model()
        me = None
        if not opts["clear"]:
            if not opts["username"]:
                raise CommandError("Kasih username kamu: python manage.py seed_chat_demo <username>")
            me = User.objects.filter(username=opts["username"]).first()
            if me is None:
                raise CommandError(
                    f"User '{opts['username']}' belum ada. Login SSO dulu sekali, atau cek daftar username di /admin/."
                )

        self._clear()
        if opts["clear"]:
            self.stdout.write(self.style.SUCCESS("Data demo chat dihapus."))
            return

        people = {}
        for username, nama, fakultas, jurusan, angkatan in PEOPLE:
            u = User.objects.create(username=username)
            u.set_unusable_password()  # akun demo gak bisa dipakai login
            u.save()
            Profile.objects.create(
                user=u, nama_lengkap=nama, fakultas=fakultas, jurusan=jurusan, angkatan=angkatan,
                bio="Akun demo untuk ngetes chat.",
            )
            people[username] = u
        bayu, sari, raka, dina = (people[p[0]] for p in PEOPLE)

        comp = Competition.objects.create(
            name="Hackathon Contest (demo)", slug=DEMO_SLUG, category="Demo",
            registration_deadline=timezone.localdate() + timedelta(days=10),
            is_approved=False,  # gak muncul di daftar lomba publik
        )

        # --- chat tim ---
        alpha = services.ensure_team_chat(DEMO_TEAM_BASE + 1, "TEAM ALPHA", [me, bayu, sari], comp)
        alpha.pin = "Demo rehearsal · Jumat 20:00 (Meet)"
        alpha.save(update_fields=["pin"])
        send = services.send_message
        send(alpha, sari, "Welcome tim! Deadline tinggal 3 hari, yuk rencanain pitch-nya.")
        send(alpha, bayu, "Aku mulai layout landing page malam ini.")
        send(alpha, me, "Mantap! Aku siapin prototype Figma-nya.")
        q = send(alpha, sari, "Oke. Demo rehearsal hari Jumat, ya?")
        send(alpha, bayu, "Jumat aman buat aku.", reply_to_id=q.pk)

        gamma = services.ensure_team_chat(DEMO_TEAM_BASE + 2, "DATA SQUAD", [me, raka], None)
        send(gamma, raka, "Dataset udah bersih, siap buat modeling.")
        send(gamma, raka, "Butuh layout visualisasi cerita dari kamu nih.")

        # --- DM ---
        dm_bayu, _ = services.get_or_create_dm(me, bayu)
        send(dm_bayu, bayu, "Nanti bisa review komponen aku?")
        send(dm_bayu, me, "Bisa, kirim aja linknya.")

        dm_sari, _ = services.get_or_create_dm(me, sari)
        send(dm_sari, sari, "Makasih udah join Team Alpha!")

        dm_dina, _ = services.get_or_create_dm(me, dina)
        send(dm_dina, dina, "Template deck-nya udah siap buat kamu.")
        send(dm_dina, me, "Sip, makasih Dina!")

        self.stdout.write(self.style.SUCCESS(
            f"Selesai! Buka /chat/ sebagai '{me.username}'. Ada 2 chat tim + 3 DM (beberapa belum dibaca)."
        ))
        self.stdout.write("Hapus lagi dengan: python manage.py seed_chat_demo --clear")

    def _clear(self):
        convs = list(
            Conversation.objects.filter(participants__user__username__startswith=DEMO_USER_PREFIX)
            .distinct()
            .values_list("pk", flat=True)
        )
        Notification.objects.filter(
            type=Notification.Type.MESSAGE, url__in=[services.room_url(i) for i in convs]
        ).delete()
        Conversation.objects.filter(pk__in=convs).delete()
        get_user_model().objects.filter(username__startswith=DEMO_USER_PREFIX).delete()
        Competition.objects.filter(slug=DEMO_SLUG).delete()