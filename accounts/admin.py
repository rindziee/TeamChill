from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Profile, Skill, User

admin.site.register(User, UserAdmin)
admin.site.register(Skill)
admin.site.register(Profile)
