from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsManager
from apps.core.tenancy import allowed_branches, get_branch

from . import selectors
from .serializers import DashboardSerializer


def branch_scope(request):
    """`?branch=all` → every branch the user may see; otherwise the working branch (X-Branch-Id)."""
    if request.query_params.get("branch") == "all":
        return "all", list(allowed_branches(request.user))
    return "branch", [get_branch(request)]


class DashboardView(APIView):
    """Today at a glance for managers and the owner. Profit parts come with the profit report."""

    permission_classes = [IsManager]

    @extend_schema(
        parameters=[
            OpenApiParameter("branch", str, description='"all" for every allowed branch'),
            OpenApiParameter("days", int, description="Chart days: 7 (default) or 30"),
        ],
        responses=DashboardSerializer,
    )
    def get(self, request):
        scope, branches = branch_scope(request)
        days = 30 if request.query_params.get("days") == "30" else 7
        data = selectors.dashboard(request.user.store_id, branches, days)
        data["scope"] = scope
        data["branches"] = [{"id": b.id, "name": b.name, "code": b.code} for b in branches]
        return Response(DashboardSerializer(data).data)
