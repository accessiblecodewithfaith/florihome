from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from .models import User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    # Surface role in the admin list view so staff can see who's who at a glance
    list_display = ("username", "email", "role", "is_staff", "date_joined")
    list_filter = DjangoUserAdmin.list_filter + ("role",)
    fieldsets = DjangoUserAdmin.fieldsets + (
        ("Flori Home Circle", {"fields": ("role", "phone")}),
    )
