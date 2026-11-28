from django.contrib import admin

from .models import Competition


@admin.register(Competition)
class CompetitionAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "registration_deadline", "is_approved")
    list_filter = ("is_approved", "category")
    search_fields = ("name", "organizer")
    prepopulated_fields = {"slug": ("name",)}
