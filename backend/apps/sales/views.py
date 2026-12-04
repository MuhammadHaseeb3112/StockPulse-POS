from django.db.models import Q
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.exceptions import BusinessError
from apps.core.permissions import IsCashier, IsManager
from apps.core.tenancy import allowed_branches, get_branch

from . import services
from .models import HeldSale, Sale
from .serializers import (
    HeldSaleSerializer,
    QuoteResultSerializer,
    QuoteSerializer,
    SaleCreateSerializer,
    SaleListSerializer,
    SaleSerializer,
    VoidSerializer,
)


def _cart_items(validated):
    return [
        {"variant": i["variant"], "quantity": i["quantity"], "manual_discount": i["manual_discount"]}
        for i in validated["items"]
    ]


class SaleViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Bills. Everyone sells; void is manager/owner."""

    permission_classes = [IsCashier]
    queryset = Sale.objects.none()

    def get_serializer_class(self):
        return SaleListSerializer if self.action == "list" else SaleSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Sale.objects.none()
        user = self.request.user
        qs = Sale.objects.for_store(user.store_id).select_related("branch", "cashier", "voided_by")
        if self.action == "list":
            qs = qs.filter(branch=get_branch(self.request))
            params = self.request.query_params
            if params.get("date"):
                qs = qs.filter(created_at__date=params["date"])
            for field in ("status", "payment_status", "customer"):
                if params.get(field):
                    qs = qs.filter(**{field: params[field]})
            if params.get("q"):
                term = params["q"].strip()
                qs = qs.filter(
                    Q(number__icontains=term)
                    | Q(customer_name__icontains=term)
                    | Q(customer_phone__icontains=term)
                )
            return qs
        return qs.filter(branch__in=allowed_branches(user)).prefetch_related(
            "items__variant__product__unit", "payments__account"
        )

    @extend_schema(
        parameters=[
            OpenApiParameter("date", str),
            OpenApiParameter("status", str),
            OpenApiParameter("payment_status", str),
            OpenApiParameter("customer", int),
            OpenApiParameter("q", str),
        ]
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @extend_schema(request=SaleCreateSerializer, responses={201: SaleSerializer, 200: SaleSerializer})
    def create(self, request):
        data = SaleCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        payload = {**data.validated_data, "items": _cart_items(data.validated_data)}
        sale, created = services.create_sale(user=request.user, branch=get_branch(request), data=payload)
        sale = Sale.objects.get(pk=sale.pk)
        return Response(
            SaleSerializer(sale, context={"request": request}).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    @extend_schema(request=QuoteSerializer, responses=QuoteResultSerializer)
    @action(detail=False, methods=["post"])
    def quote(self, request):
        data = QuoteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        priced = services.quote(
            user=request.user,
            branch=get_branch(request),
            items=_cart_items(data.validated_data),
            bill_discount=data.validated_data["bill_discount"],
        )
        return Response(QuoteResultSerializer(priced).data)

    @extend_schema(responses=SaleSerializer)
    @action(detail=False, methods=["get"], url_path=r"by-number/(?P<number>[^/]+)")
    def by_number(self, request, number=None):
        sale = self.get_queryset().filter(number__iexact=number.strip()).first()
        if sale is None:
            raise BusinessError(
                "No bill with this number.", "not_found", status_code=status.HTTP_404_NOT_FOUND
            )
        return Response(SaleSerializer(sale, context={"request": request}).data)

    @extend_schema(request=VoidSerializer, responses=SaleSerializer)
    @action(detail=True, methods=["post"], permission_classes=[IsManager])
    def void(self, request, pk=None):
        data = VoidSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        sale = services.void_sale(
            user=request.user, sale=self.get_object(), reason=data.validated_data["reason"]
        )
        return Response(SaleSerializer(Sale.objects.get(pk=sale.pk), context={"request": request}).data)


class HeldSaleViewSet(
    mixins.ListModelMixin, mixins.CreateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet
):
    """Carts put aside at the till of the current branch."""

    permission_classes = [IsCashier]
    serializer_class = HeldSaleSerializer
    pagination_class = None
    queryset = HeldSale.objects.none()

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return HeldSale.objects.none()
        return (
            HeldSale.objects.for_store(self.request.user.store_id)
            .filter(branch=get_branch(self.request))
            .select_related("cashier")
        )

    def perform_create(self, serializer):
        if self.get_queryset().count() >= 50:
            raise BusinessError("Too many held bills. Finish or delete some first.", "too_many_held")
        serializer.save(
            store_id=self.request.user.store_id, branch=get_branch(self.request), cashier=self.request.user
        )
