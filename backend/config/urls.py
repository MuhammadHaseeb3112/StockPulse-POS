from django.conf import settings
from django.contrib import admin
from django.urls import include, path

from apps.accounts.admin_login import LockoutAdminLoginForm
from apps.core.docs_views import DocsView, SchemaView

# Admin login with a lockout (5 wrong passwords → 15 minutes).
admin.site.login_form = LockoutAdminLoginForm

api_v1 = [
    path("", include("apps.core.urls")),
    path("auth/", include("apps.accounts.urls")),
    path("", include("apps.tenants.urls")),
    path("catalog/", include("apps.catalog.urls")),
    path("inventory/", include("apps.inventory.urls")),
    path("customers/", include("apps.customers.urls")),
    path("promotions/", include("apps.promotions.urls")),
    path("sales/", include("apps.sales.urls")),
    path("returns/", include("apps.returns.urls")),
    path("reports/", include("apps.reports.urls")),
]

urlpatterns = [
    # Production keeps the admin on a secret path (ADMIN_URL in .env), not /admin/.
    path(settings.ADMIN_URL, admin.site.urls),
    path("api/v1/", include(api_v1)),
    path("api/health/", include("apps.core.health_urls")),
    # Only with DEBUG=True or for a logged-in staff user; a 404 for everyone else.
    path("api/schema/", SchemaView.as_view(), name="schema"),
    path("api/docs/", DocsView.as_view(url_name="schema"), name="api-docs"),
]

handler404 = "apps.core.views.not_found"
