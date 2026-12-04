from django.db.models import Q
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from apps.core.exceptions import BusinessError
from apps.core.permissions import IsCashier, IsManager
from apps.core.tenancy import get_branch
from apps.sales.models import Sale, SaleStatus
from apps.sales.serializers import SaleListSerializer

from . import services
from .models import Customer, CustomerPayment
from .serializers import (
    CustomerPaymentSerializer,
    CustomerSerializer,
    LedgerEntrySerializer,
    ReceivePaymentSerializer,
)


class CustomerViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Customers and their khata. Everyone adds and reads; manager/owner change (incl. credit limit)."""

    serializer_class = CustomerSerializer
    queryset = Customer.objects.none()
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_permissions(self):
        if self.action == "partial_update":
            return [IsManager()]
        return [IsCashier()]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Customer.objects.none()
        qs = Customer.objects.for_store(self.request.user.store_id)
        params = self.request.query_params
        if self.action == "list":
            term = (params.get("search") or "").strip()
            if term:
                digits = "".join(ch for ch in term if ch.isdigit())
                cond = Q(name__icontains=term)
                if len(digits) >= 3:
                    cond |= Q(phone__contains=digits.lstrip("0") if digits.startswith("92") else digits)
                qs = qs.filter(cond)
            if params.get("has_balance") in ("1", "true"):
                qs = qs.filter(balance__gt=0)
            if params.get("is_active") in ("1", "true"):
                qs = qs.filter(is_active=True)
        return qs.order_by("name", "id")

    @extend_schema(parameters=[OpenApiParameter("search", str), OpenApiParameter("has_balance", bool)])
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    def create(self, request, *args, **kwargs):
        data = CustomerSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        fields = {k: v for k, v in data.validated_data.items() if k != "is_active"}
        if "credit_limit" in fields and fields["credit_limit"] is not None and request.user.role == "cashier":
            fields.pop("credit_limit")
        customer = services.create_customer(store=request.user.store, **fields)
        return Response(CustomerSerializer(customer).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        data = CustomerSerializer(data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        customer = services.update_customer(self.get_object(), **data.validated_data)
        return Response(CustomerSerializer(customer).data)

    @extend_schema(responses=LedgerEntrySerializer(many=True))
    @action(detail=True, methods=["get"])
    def ledger(self, request, pk=None):
        customer = self.get_object()
        qs = customer.ledger.select_related("sale", "customer_payment", "user").order_by("-created_at", "-id")
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(LedgerEntrySerializer(page, many=True).data)

    @extend_schema(responses=SaleListSerializer(many=True))
    @action(detail=True, methods=["get"])
    def bills(self, request, pk=None):
        customer = self.get_object()
        qs = (
            Sale.objects.for_store(customer.store_id)
            .filter(customer=customer)
            .select_related("branch", "cashier")
        )
        if request.query_params.get("open") in ("1", "true"):
            qs = qs.filter(status=SaleStatus.COMPLETED, balance_due__gt=0)
        page = self.paginate_queryset(qs.order_by("-created_at", "-id"))
        return self.get_paginated_response(SaleListSerializer(page, many=True).data)

    @extend_schema(
        request={
            "multipart/form-data": ReceivePaymentSerializer,
            "application/json": ReceivePaymentSerializer,
        },
        responses=CustomerPaymentSerializer,
    )
    @action(detail=True, methods=["get", "post"])
    def payments(self, request, pk=None):
        customer = self.get_object()
        if request.method == "GET":
            qs = CustomerPayment.objects.for_store(customer.store_id).filter(customer=customer)
            page = self.paginate_queryset(qs.select_related("account", "user", "customer"))
            return self.get_paginated_response(CustomerPaymentSerializer(page, many=True).data)
        data = ReceivePaymentSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        v = data.validated_data
        sale = None
        if v.get("sale"):
            sale = Sale.objects.for_store(customer.store_id).filter(pk=v["sale"], customer=customer).first()
            if sale is None:
                raise BusinessError("Bill not found for this customer.", "not_found")
        payment = services.receive_payment(
            user=request.user,
            branch=get_branch(request),
            customer=customer,
            amount=v["amount"],
            method=v["method"],
            account=v.get("account"),
            reference=v.get("reference", ""),
            sale=sale,
            note=v.get("note", ""),
            slip=v.get("slip"),
        )
        return Response(
            CustomerPaymentSerializer(payment, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(
        parameters=[OpenApiParameter("days", int, description="Also bills due in the next N days")],
        responses=SaleListSerializer(many=True),
    )
    @action(detail=False, methods=["get"])
    def due(self, request):
        """Udhaar bills due today or overdue (oldest due date first)."""
        try:
            days = max(0, min(int(request.query_params.get("days", 0)), 60))
        except ValueError:
            days = 0
        until = timezone.localdate() + timezone.timedelta(days=days)
        qs = (
            Sale.objects.for_store(request.user.store_id)
            .filter(status=SaleStatus.COMPLETED, balance_due__gt=0, due_date__lte=until)
            .select_related("branch", "cashier")
            .order_by("due_date", "created_at")
        )
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(SaleListSerializer(page, many=True).data)
