from django.contrib import admin

from .models import Branch, Store


class BranchInline(admin.TabularInline):
    model = Branch
    extra = 0
    fields = ("name", "code", "phone", "is_active")


@admin.register(Store)
class StoreAdmin(admin.ModelAdmin):
    list_display = ("name", "phone", "currency", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name", "phone")
    inlines = [BranchInline]


@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "store", "is_active")
    list_filter = ("is_active", "store")
    search_fields = ("name", "code", "store__name")
