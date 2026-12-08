from django.contrib import admin

from .models import Match, PartnerSearch, Swipe


@admin.register(PartnerSearch)
class PartnerSearchAdmin(admin.ModelAdmin):
    list_display = ("user", "competition", "is_active", "created_at")
    list_filter = ("is_active", "competition")
    search_fields = ("user__username", "user__profile__nama_lengkap")


@admin.register(Swipe)
class SwipeAdmin(admin.ModelAdmin):
    list_display = ("from_user", "to_user", "competition", "liked", "created_at")
    list_filter = ("liked", "competition")


@admin.register(Match)
class MatchAdmin(admin.ModelAdmin):
    list_display = ("user_a", "user_b", "competition", "created_at")
    list_filter = ("competition",)
