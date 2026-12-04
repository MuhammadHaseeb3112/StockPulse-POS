from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils import timezone

from .models import User, UserBranch
from .services import generate_temporary_password


class UserBranchInline(admin.TabularInline):
    model = UserBranch
    extra = 0


@admin.action(description="Give a temporary password (user must change it on login)")
def give_temporary_password(modeladmin, request, queryset):
    for user in queryset:
        password = generate_temporary_password()
        user.set_password(password)
        user.must_change_password = True
        user.tokens_valid_after = timezone.now()
        user.save()
        messages.warning(request, f"{user.username}: temporary password {password} (shown only once)")


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("username", "first_name", "store", "role", "is_active", "is_superuser")
    list_filter = ("role", "is_active", "is_superuser", "store")
    search_fields = ("username", "first_name", "last_name", "email", "phone")
    list_select_related = ("store",)
    actions = [give_temporary_password]
    fieldsets = (
        *BaseUserAdmin.fieldsets,
        ("Store", {"fields": ("store", "role", "default_branch", "phone", "must_change_password")}),
    )
    add_fieldsets = (
        *BaseUserAdmin.add_fieldsets,
        ("Store", {"fields": ("store", "role")}),
    )
    inlines = [UserBranchInline]
