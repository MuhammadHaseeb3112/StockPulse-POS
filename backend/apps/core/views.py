from django.db import connection
from django.http import JsonResponse
from django.views.defaults import page_not_found
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


class HealthView(APIView):
    """Used by Docker and uptime checks. No login needed."""

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(responses={200: dict, 503: dict})
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
            db_ok = True
        except Exception:
            db_ok = False
        body = {"status": "ok" if db_ok else "error", "database": db_ok}
        return Response(body, status=200 if db_ok else 503)


def not_found(request, exception=None):
    """404 for unknown URLs: JSON error shape under /api/, normal page elsewhere."""
    if request.path.startswith("/api/"):
        return JsonResponse(
            {"code": "not_found", "message": "This address does not exist.", "fields": {}}, status=404
        )
    return page_not_found(request, exception)
