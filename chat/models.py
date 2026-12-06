from django.conf import settings
from django.db import models
from django.utils import timezone


class Conversation(models.Model):
    """Satu 'ruang' chat. Ada dua jenis:

    - DM    : 2 orang. Dijamin cuma ada 1 DM per pasangan user (lewat `dm_key`).
    - GROUP : chat tim. Nyambung ke Team lewat `team_id` (lihat catatan di bawah).

    CATATAN soal Team: model `teams.Team` belum ada waktu chat ini dibuat, jadi `team_id`
    sengaja cuma angka (bukan ForeignKey) supaya chat gak ke-block migration punya app teams.
    Kalau Team udah jadi dan mau dibikin FK beneran: ganti ke
    `team = ForeignKey("teams.Team", null=True, blank=True, ...)` + migration data.
    """

    class Type(models.TextChoices):
        DM = "dm", "Direct message"
        GROUP = "group", "Group / chat tim"

    type = models.CharField(max_length=10, choices=Type.choices)
    name = models.CharField(max_length=120, blank=True)  # kosong untuk DM (nama = lawan bicara)
    competition = models.ForeignKey(
        "competitions.Competition", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    team_id = models.PositiveIntegerField(
        null=True, blank=True, unique=True, help_text="ID Team di app teams (chat tim). Kosong untuk DM."
    )
    dm_key = models.CharField(max_length=40, null=True, blank=True, unique=True, editable=False)
    pin = models.CharField(max_length=200, blank=True)  # catatan yang di-pin di atas chat
    created_at = models.DateTimeField(auto_now_add=True)
    last_message_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-last_message_at"]

    def __str__(self):
        return self.name or f"{self.get_type_display()} #{self.pk}"


class Participant(models.Model):
    """User yang ada di sebuah Conversation + sampai pesan mana dia udah baca."""

    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="participants")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="chat_participations")
    joined_at = models.DateTimeField(auto_now_add=True)
    # id pesan terakhir yang udah dibaca. Unread = pesan orang lain dengan id > last_read_id.
    last_read_id = models.BigIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["conversation", "user"], name="uniq_chat_participant")
        ]

    def __str__(self):
        return f"{self.user} in {self.conversation_id}"


class Message(models.Model):
    class Kind(models.TextChoices):
        TEXT = "text", "Teks"
        SYSTEM = "system", "Sistem"  # mis. "Dina bergabung ke tim"

    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    # null = pesan sistem, atau akun pengirimnya udah dihapus
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="chat_messages"
    )
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.TEXT)
    text = models.TextField()
    reply_to = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="replies")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        indexes = [models.Index(fields=["conversation", "id"], name="chat_msg_conv_id_idx")]

    def __str__(self):
        return f"#{self.pk} {self.text[:30]}"


class MessageReaction(models.Model):
    """Reaksi hati (love) di sebuah pesan. Satu user maksimal 1 reaksi per pesan."""

    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name="reactions")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["message", "user"], name="uniq_chat_reaction")
        ]