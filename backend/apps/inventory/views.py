from django.db.models import Q
from django_filters import rest_framework as filters
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import ProductVariant
from apps.catalog.selectors import low_stock_variant_ids, stock_map
from apps.catalog.serializers import VariantSerializer
from apps.core.exceptions import BusinessError
from apps.core.pagination import StandardPagination
from apps.core.permissions import IsCashier, IsManager
from apps.core.tenancy import allowed_branches, get_branch
from apps.tenants.models import Branch

from . import services
from .models import StockMovement
from .serializers import AdjustSerializer, MovementSerializer, ReceiveSerializer, TransferSerializer


class StockView(APIView):
    """Stock of every variant in the current branch. `?q=`, `?low=1`, `?product=`."""

    permission_classes = [IsCashier]

    @extend_schema(
        parameters=[
            OpenApiParameter("q", str),
            OpenApiParameter("low", bool),
            OpenApiParameter("product", int),
        ],
        responses=VariantSerializer(many=True),
    )
    def get(self, request):
        branch = get_branch(request)
        params = request.query_params
        qs = (
            ProductVariant.objects.for_store(request.user.store_id)
            .filter(is_active=True, product__is_active=True)
            .select_related("product__unit")
        )
        if params.get("product"):
            qs = qs.filter(product_id=params["product"])
        if params.get("q"):
            term = params["q"].strip()
            qs = qs.filter(
                Q(sku__icontains=term)
                | Q(barcode=term)
                | Q(product__name__icontains=term)
                | Q(product__article_no__icontains=term)
            )
        if params.get("low") in ("true", "1"):
            qs = qs.filter(pk__in=low_stock_variant_ids(qs.values("pk"), branch))
        qs = qs.order_by("product__name", "id")

        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        ctx = {"request": request, "stock_map": stock_map([v.pk for v in page], branch)}
        rows = VariantSerializer(page, many=True, context=ctx).data
        for row, variant in zip(rows, page, strict=True):
            row["product_name"] = variant.product.name
            row["article_no"] = variant.product.article_no
            row["unit"] = variant.product.unit.short_name
            row["allow_decimal"] = variant.product.unit.allow_decimal
        return paginator.get_paginated_response(rows)


def _variant(request, pk):
    variant = (
        ProductVariant.objects.for_store(request.user.store_id)
        .select_related("product__unit")
        .filter(pk=pk)
        .first()
    )
    if variant is None:
        raise BusinessError("Item not found.", "variant_not_found", status_code=status.HTTP_404_NOT_FOUND)
    return variant


class ReceiveView(APIView):
    permission_classes = [IsManager]

    @extend_schema(
        request=ReceiveSerializer,
        responses=inline_serializer("Received", {"movements": serializers.IntegerField()}),
    )
    def post(self, request):
        serializer = ReceiveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        movements = services.receive_stock(
            user=request.user,
            branch=get_branch(request),
            lines=data["lines"],
            reference=data["reference"],
            note=data["note"],
        )
        return Response({"movements": len(movements)}, status=status.HTTP_201_CREATED)


class AdjustView(APIView):
    permission_classes = [IsManager]

    @extend_schema(request=AdjustSerializer, responses=MovementSerializer)
    def post(self, request):
        serializer = AdjustSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        movement = services.adjust_stock(
            user=request.user,
            branch=get_branch(request),
            variant=_variant(request, data["variant"]),
            reason=data["reason"],
            quantity_change=data.get("quantity_change"),
            counted=data.get("counted"),
            note=data["note"],
        )
        return Response(
            MovementSerializer(movement, context={"request": request}).data, status=status.HTTP_201_CREATED
        )


class TransferView(APIView):
    """Send stock from the current branch to another branch of the store (arrives at once)."""

    permission_classes = [IsManager]

    @extend_schema(
        request=TransferSerializer,
        responses=inline_serializer("Transferred", {"reference": serializers.CharField()}),
    )
    def post(self, request):
        serializer = TransferSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        to_branch = Branch.objects.for_store(request.user.store_id).filter(pk=data["to_branch"]).first()
        if to_branch is None:
            raise BusinessError(
                "Branch not found.", "branch_not_allowed", status_code=status.HTTP_403_FORBIDDEN
            )
        reference = services.transfer_stock(
            user=request.user,
            from_branch=get_branch(request),
            to_branch=to_branch,
            lines=data["lines"],
            note=data["note"],
        )
        return Response({"reference": reference}, status=status.HTTP_201_CREATED)


class MovementFilter(filters.FilterSet):
    date_from = filters.DateFilter(field_name="created_at", lookup_expr="date__gte")
    date_to = filters.DateFilter(field_name="created_at", lookup_expr="date__lte")

    class Meta:
        model = StockMovement
        fields = ["variant", "movement_type", "reason", "reference"]


class MovementViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """Stock history of the current branch (manager/owner). `?all_branches=1` for the owner."""

    permission_classes = [IsManager]
    serializer_class = MovementSerializer
    filterset_class = MovementFilter
    queryset = StockMovement.objects.none()

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return StockMovement.objects.none()
        qs = StockMovement.objects.for_store(self.request.user.store_id).select_related(
            "variant__product__unit", "branch", "user"
        )
        if self.request.query_params.get("all_branches") in ("true", "1"):
            qs = qs.filter(branch__in=allowed_branches(self.request.user))
        else:
            qs = qs.filter(branch=get_branch(self.request))
        return qs.order_by("-created_at", "-id")
