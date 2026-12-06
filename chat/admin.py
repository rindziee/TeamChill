from django.contrib import admin

from .models import Conversation, Message, MessageReaction, Participant


class ParticipantInline(admin.TabularInline):
    model = Participant
    extra = 0
    raw_id_fields = ("user",)


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("id", "type", "name", "team_id", "competition", "last_message_at")
    list_filter = ("type",)
    search_fields = ("name",)
    inlines = [ParticipantInline]


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("id", "conversation", "sender", "kind", "short_text", "created_at")
    list_filter = ("kind",)
    search_fields = ("text", "sender__username")
    raw_id_fields = ("conversation", "sender", "reply_to")

    @admin.display(description="Isi")
    def short_text(self, obj):
        return obj.text[:60]


admin.site.register(MessageReaction)