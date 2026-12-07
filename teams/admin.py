from django.contrib import admin

from .models import JoinRequest, Team, TeamMember


class TeamMemberInline(admin.TabularInline):
    model = TeamMember
    extra = 0


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ("nama", "competition", "leader", "max_members", "created_at")
    list_filter = ("competition",)
    search_fields = ("nama", "leader__username")
    inlines = [TeamMemberInline]
    filter_horizontal = ("skills_wanted",)


@admin.register(JoinRequest)
class JoinRequestAdmin(admin.ModelAdmin):
    list_display = ("team", "user", "status", "created_at")
    list_filter = ("status",)


admin.site.register(TeamMember)
