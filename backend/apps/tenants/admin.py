from django.contrib import admin
from django.template.response import TemplateResponse
from django.urls import path

from apps.core.exceptions import BusinessError

from .forms import CreateStoreWithOwnerForm
from .models import Branch, PaymentAccount, Store
from .services import create_store_with_owner


class BranchInline(admin.TabularInline):
    model = Branch
    extra = 0
    fields = ("name", "code", "phone", "is_active")


class PaymentAccountInline(admin.TabularInline):
    model = PaymentAccount
    extra = 0
    fields = ("name", "account_type", "account_number", "is_active")


@admin.register(Store)
class StoreAdmin(admin.ModelAdmin):
    list_display = ("name", "store_type", "phone", "is_active", "created_at")
    list_filter = ("store_type", "is_active")
    search_fields = ("name", "phone")
    inlines = [BranchInline, PaymentAccountInline]
    fieldsets = (
        (None, {"fields": ("name", "store_type", "phone", "address", "ntn", "is_active")}),
        ("Tax", {"fields": ("tax_rate", "prices_include_tax")}),
        (
            "Rules",
            {
                "fields": (
                    "cashier_max_discount_percent",
                    "managers_can_see_cost",
                    "cashiers_can_give_credit",
                    "allow_manual_discount_on_promo",
                    "allow_negative_stock",
                    "return_days_limit",
                )
            },
        ),
        ("Printing", {"fields": ("receipt_header", "receipt_footer", "label_mode", "label_show_sku")}),
    )

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if change and "store_type" in form.changed_data:
            # New type: add its missing default units/size sets. Nothing old is removed or changed.
            from apps.catalog.seed import seed_store_catalog

            seed_store_catalog(obj)

    def has_add_permission(self, request):
        # A store must always get a branch and an owner: use "Create store + owner" instead.
        return False

    def can_create_with_owner(self, request):
        return request.user.is_active and request.user.is_superuser

    def get_urls(self):
        custom = [
            path(
                "create-with-owner/",
                self.admin_site.admin_view(self.create_with_owner_view),
                name="tenants_store_create_with_owner",
            )
        ]
        return custom + super().get_urls()

    def create_with_owner_view(self, request):
        if not self.can_create_with_owner(request):
            from django.core.exceptions import PermissionDenied

            raise PermissionDenied
        form = CreateStoreWithOwnerForm(request.POST or None)
        context = {**self.admin_site.each_context(request), "opts": self.model._meta, "form": form}
        if request.method == "POST" and form.is_valid():
            try:
                store, branch, owner, password = create_store_with_owner(**form.cleaned_data)
            except BusinessError as exc:
                context["error"] = exc.message
            else:
                context["created"] = {"store": store, "branch": branch, "owner": owner, "password": password}
        return TemplateResponse(request, "admin/tenants/store/create_with_owner.html", context)


@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "store", "is_active")
    list_filter = ("is_active", "store")
    search_fields = ("name", "code", "store__name")


@admin.register(PaymentAccount)
class PaymentAccountAdmin(admin.ModelAdmin):
    list_display = ("name", "account_type", "store", "is_active")
    list_filter = ("account_type", "is_active", "store")
    search_fields = ("name", "store__name")
