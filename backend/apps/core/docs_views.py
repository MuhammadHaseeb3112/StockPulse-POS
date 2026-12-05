"""
API schema and Swagger docs. Open in development (DEBUG=True); in production only a staff user
who is logged in to the Django admin can open them. Everyone else gets a 404, so the full API
map is not public.
"""

from django.conf import settings
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerSplitView
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import NotFound
from rest_framework.permissions import AllowAny

from apps.accounts.authentication import StockPulseJWTAuthentication


class _DocsGuard:
    authentication_classes = [SessionAuthentication, StockPulseJWTAuthentication]
    permission_classes = [AllowAny]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        user = request.user
        if not (settings.DEBUG or (user and user.is_authenticated and user.is_staff)):
            raise NotFound()


class SchemaView(_DocsGuard, SpectacularAPIView):
    pass


class DocsView(_DocsGuard, SpectacularSwaggerSplitView):
    """Split view: its script is a separate file, so the page works with a strict CSP."""
