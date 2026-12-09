from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Profile, Skill, User


class ProfileInline(admin.StackedInline):
    model = Profile
    can_delete = False
    extra = 0
    fieldsets = (
        ("Info pribadi", {"fields": ("nama_lengkap", "handle", "foto", "fakultas", "jurusan", "angkatan", "bio")}),
        ("Skill & preferensi", {"fields": ("skills", "looking_for", "status", "jam_per_minggu")}),
        ("Tautan", {"fields": ("github", "linkedin", "portfolio")}),
    )


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    inlines = [ProfileInline]
    list_display = ("username", "get_full_name", "email", "jurusan", "angkatan", "status_profil", "is_active", "is_staff")
    list_filter = UserAdmin.list_filter + ("profile__status", "profile__angkatan")
    search_fields = UserAdmin.search_fields + ("profile__nama_lengkap", "profile__jurusan")

    @admin.display(description="Nama lengkap")
    def get_full_name(self, obj):
        return obj.get_full_name() or "-"

    @admin.display(description="Jurusan")
    def jurusan(self, obj):
        return getattr(getattr(obj, "profile", None), "jurusan", "-")

    @admin.display(description="Angkatan")
    def angkatan(self, obj):
        return getattr(getattr(obj, "profile", None), "angkatan", "-")

    @admin.display(description="Status profil")
    def status_profil(self, obj):
        profile = getattr(obj, "profile", None)
        if not profile:
            return "Belum ada profil"
        return profile.get_status_display()


@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    search_fields = ("name",)
    list_display = ("name", "jumlah_profil")

    @admin.display(description="Dipakai profil")
    def jumlah_profil(self, obj):
        return obj.profiles.count()


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("nama_lengkap", "user", "jurusan", "angkatan", "status", "jumlah_skill")
    list_filter = ("status", "jurusan", "angkatan", "jam_per_minggu")
    search_fields = ("user__username", "nama_lengkap", "handle", "jurusan", "bio")
    autocomplete_fields = ("skills",)
    readonly_fields = ("jumlah_skill",)

    fieldsets = (
        ("Akun", {"fields": ("user", "handle")}),
        ("Info pribadi", {"fields": ("nama_lengkap", "foto", "fakultas", "jurusan", "angkatan", "bio")}),
        ("Skill & preferensi", {"fields": ("skills", "jumlah_skill", "looking_for", "status", "jam_per_minggu")}),
        ("Tautan", {"fields": ("github", "linkedin", "portfolio")}),
    )

    @admin.display(description="Jumlah skill")
    def jumlah_skill(self, obj):
        return obj.skills.count()
