from django.utils import timezone
from django.utils.dateparse import parse_date
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.exceptions import BusinessError
from apps.core.permissions import IsManager, IsOwner
from apps.core.roles import Role, role_at_least
from apps.core.tenancy import allowed_branches, get_branch

from . import owner_reports, selectors
from .serializers import (
    AdjustmentsReportSerializer,
    DailyReportSerializer,
    DashboardSerializer,
    ProfitReportSerializer,
    UdhaarReportSerializer,
    VoidedReportSerializer,
)


def branch_scope(request):
    """`?branch=all` → every branch the user may see; otherwise the working branch (X-Branch-Id)."""
    if request.query_params.get("branch") == "all":
        return "all", list(allowed_branches(request.user))
    return "branch", [get_branch(request)]


def day_param(request, name="date"):
    """`?date=YYYY-MM-DD`, default today; never in the future."""
    raw = request.query_params.get(name)
    if not raw:
        return timezone.localdate()
    day = parse_date(raw)
    if day is None:
        raise BusinessError("Use a date like 2026-12-05.", "bad_date", fields={name: ["Invalid date."]})
    if day > timezone.localdate():
        raise BusinessError("This date is in the future.", "future_date", fields={name: ["Future date."]})
    return day


MAX_RANGE_DAYS = 366


def range_params(request):
    """`?from=&to=` (YYYY-MM-DD). Default: this month so far. At most 366 days."""
    today = timezone.localdate()
    end = day_param(request, "to") if request.query_params.get("to") else today
    start = day_param(request, "from") if request.query_params.get("from") else end.replace(day=1)
    if start > end:
        raise BusinessError(
            "Start date is after the end date.", "bad_range", fields={"from": ["After 'to'."]}
        )
    if (end - start).days >= MAX_RANGE_DAYS:
        raise BusinessError("Choose at most one year.", "range_too_long", fields={"from": ["Max 366 days."]})
    return start, end


def scoped(request, data):
    scope, branches = branch_scope(request)
    data["scope"] = scope
    data["branches"] = [{"id": b.id, "name": b.name, "code": b.code} for b in branches]
    return data


RANGE_PARAMS = [
    OpenApiParameter("from", str, description="YYYY-MM-DD, default first day of this month"),
    OpenApiParameter("to", str, description="YYYY-MM-DD, default today"),
]

BRANCH_PARAM = OpenApiParameter("branch", str, description='"all" for every allowed branch')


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
        data["profit"] = None
        if role_at_least(request.user.role, Role.OWNER):
            today = data["date"]
            data["profit"] = owner_reports.profit_report(request.user.store_id, branches, today, today)[
                "total"
            ]
        data["scope"] = scope
        data["branches"] = [{"id": b.id, "name": b.name, "code": b.code} for b in branches]
        return Response(DashboardSerializer(data).data)


class DailyReportView(APIView):
    """Money of one day: per payment method and account, expected cash in the drawer, cashiers."""

    permission_classes = [IsManager]

    @extend_schema(
        parameters=[BRANCH_PARAM, OpenApiParameter("date", str, description="YYYY-MM-DD, default today")],
        responses=DailyReportSerializer,
    )
    def get(self, request):
        scope, branches = branch_scope(request)
        data = selectors.daily_report(request.user.store_id, branches, day_param(request))
        data["scope"] = scope
        data["branches"] = [{"id": b.id, "name": b.name, "code": b.code} for b in branches]
        return Response(DailyReportSerializer(data).data)


class UdhaarReportView(APIView):
    """Udhaar outstanding: per customer and bill, due date, days late, aging."""

    permission_classes = [IsManager]

    @extend_schema(
        parameters=[
            BRANCH_PARAM,
            OpenApiParameter("status", str, description="overdue, due_today or not_due"),
            OpenApiParameter("q", str, description="Customer name, mobile or bill number"),
        ],
        responses=UdhaarReportSerializer,
    )
    def get(self, request):
        _, branches = branch_scope(request)
        status = request.query_params.get("status", "")
        if status not in ("", "overdue", "due_today", "not_due"):
            raise BusinessError("Unknown status.", "bad_status", fields={"status": ["Unknown."]})
        data = owner_reports.udhaar_outstanding(
            request.user.store_id,
            branches,
            timezone.localdate(),
            status,
            request.query_params.get("q", "").strip(),
        )
        return Response(UdhaarReportSerializer(scoped(request, data)).data)


class ProfitReportView(APIView):
    """Owner only: net sales, cost of goods sold, gross profit, stock loss, net profit; optional groups."""

    permission_classes = [IsOwner]

    @extend_schema(
        parameters=[
            BRANCH_PARAM,
            *RANGE_PARAMS,
            OpenApiParameter("group_by", str, description=", ".join(owner_reports.GROUPS)),
        ],
        responses=ProfitReportSerializer,
    )
    def get(self, request):
        _, branches = branch_scope(request)
        start, end = range_params(request)
        group_by = request.query_params.get("group_by", "")
        if group_by and group_by not in owner_reports.GROUPS:
            raise BusinessError("Unknown grouping.", "bad_group_by", fields={"group_by": ["Unknown."]})
        data = owner_reports.profit_report(request.user.store_id, branches, start, end, group_by)
        return Response(ProfitReportSerializer(scoped(request, data)).data)


class VoidedReportView(APIView):
    """Owner only: bills voided in a date range, who voided them and why."""

    permission_classes = [IsOwner]

    @extend_schema(parameters=[BRANCH_PARAM, *RANGE_PARAMS], responses=VoidedReportSerializer)
    def get(self, request):
        _, branches = branch_scope(request)
        start, end = range_params(request)
        data = owner_reports.voided_bills(request.user.store_id, branches, start, end)
        return Response(VoidedReportSerializer(scoped(request, data)).data)


class AdjustmentsReportView(APIView):
    """Owner only: stock adjustments (damaged, lost, waste, gift, counts) with value at cost."""

    permission_classes = [IsOwner]

    @extend_schema(
        parameters=[BRANCH_PARAM, *RANGE_PARAMS, OpenApiParameter("reason", str)],
        responses=AdjustmentsReportSerializer,
    )
    def get(self, request):
        _, branches = branch_scope(request)
        start, end = range_params(request)
        reason = request.query_params.get("reason", "")
        data = owner_reports.adjustments(request.user.store_id, branches, start, end, reason)
        return Response(AdjustmentsReportSerializer(scoped(request, data)).data)
