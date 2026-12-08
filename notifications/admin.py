from django.contrib import admin

from .models import Notification, NotificationPreference


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("recipient", "type", "short_message", "is_read", "created_at")
    list_filter = ("type", "is_read", "created_at")
    search_fields = ("recipient__username", "message")
    date_hierarchy = "created_at"
    list_per_page = 50
    actions = ["mark_read", "mark_unread"]

    @admin.display(description="Message")
    def short_message(self, obj):
        return obj.message if len(obj.message) <= 60 else obj.message[:57] + "..."

    @admin.action(description="Mark selected notifications as read")
    def mark_read(self, request, queryset):
        count = queryset.update(is_read=True)
        self.message_user(request, f"{count} notification(s) marked as read.")

    @admin.action(description="Mark selected notifications as unread")
    def mark_unread(self, request, queryset):
        count = queryset.update(is_read=False)
        self.message_user(request, f"{count} notification(s) marked as unread.")


@admin.register(NotificationPreference)
class NotificationPreferenceAdmin(admin.ModelAdmin):
    list_display = ("user", "muted")
    search_fields = ("user__username",)
