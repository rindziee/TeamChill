from django.contrib import admin

from .models import StoredFile


@admin.register(StoredFile)
class StoredFileAdmin(admin.ModelAdmin):
    list_display = ("name", "content_type", "size", "created_at")
    exclude = ("data",)  # jangan render ratusan KB biner di form admin
    readonly_fields = ("name", "content_type", "size", "created_at")
