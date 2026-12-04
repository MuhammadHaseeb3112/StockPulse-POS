from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User, UserBranch


class UserBranchInline(admin.TabularInline):
    model = UserBranch
    extra = 0


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("username", "first_name", "store", "role", "is_active", "is_superuser")
    list_filter = ("role", "is_active", "is_superuser", "store")
    search_fields = ("username", "first_name", "last_name", "email", "phone")
    fieldsets = (
        *BaseUserAdmin.fieldsets,
        ("Store", {"fields": ("store", "role", "default_branch", "phone", "must_change_password")}),
    )
    inlines = [UserBranchInline]
