from django.utils import timezone
from django.utils.dateparse import parse_datetime
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.catalog.models import ProductVariant
from apps.core.exceptions import BusinessError
from apps.core.money import ZERO, money
from apps.core.permissions import IsManager, IsStoreMember
from apps.core.roles import Role, role_at_least
from apps.core.tenancy import StoreScopedMixin, get_branch

from . import services
from .models import Promotion
from .selectors import PromoPrice, PromotionFinder, matching_variants, unit_discount
from .serializers import MatchesSerializer, PreviewSerializer, PromotionInSerializer, PromotionSerializer

MATCH_LIMIT = 100


def _price_row(variant, found):
    list_price = money(variant.effective_price)
    return {
        "variant": variant.id,
        "sku": variant.sku,
        "product_name": variant.product.name,
        "size": variant.size,
        "color": variant.color,
        "list_price": list_price,
        "discount": found.discount if found else ZERO,
        "price": found.price if found else list_price,
        "promotion": found.promotion if found else None,
    }


class PromotionViewSet(
    StoreScopedMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """
    Eid / season sales. Manager or owner. No delete: turn a promotion off with `is_active: false`.
    `?status=running|upcoming|ended|off`, `?q=` name.
    """

    queryset = Promotion.objects.prefetch_related(
        "branch_links__branch",
        "targets__category",
        "targets__brand",
        "targets__product",
        "targets__variant__product",
    )
    serializer_class = PromotionSerializer
    permission_classes = [IsManager]
    http_method_names = ["get", "post", "patch", "head", "options"]
    filter_backends = []

    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        now = timezone.now()
        state = params.get("status")
        if state == "running":
            qs = qs.filter(is_active=True, starts_at__lte=now, ends_at__gt=now)
        elif state == "upcoming":
            qs = qs.filter(is_active=True, starts_at__gt=now)
        elif state == "ended":
            qs = qs.filter(is_active=True, ends_at__lte=now)
        elif state == "off":
            qs = qs.filter(is_active=False)
        if params.get("q"):
            qs = qs.filter(name__icontains=params["q"].strip())
        return qs

    def _output(self, promotion, code=status.HTTP_200_OK):
        promotion = self.get_queryset().get(pk=promotion.pk)
        return Response(PromotionSerializer(promotion).data, status=code)

    @extend_schema(request=PromotionInSerializer, responses=PromotionSerializer)
    def create(self, request, *args, **kwargs):
        data = PromotionInSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        promotion = services.save_promotion(user=request.user, data=data.validated_data)
        return self._output(promotion, status.HTTP_201_CREATED)

    @extend_schema(request=PromotionInSerializer, responses=PromotionSerializer)
    def partial_update(self, request, *args, **kwargs):
        instance = self.get_object()
        data = PromotionInSerializer(data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        promotion = services.save_promotion(user=request.user, data=data.validated_data, instance=instance)
        return self._output(promotion)

    @extend_schema(responses=MatchesSerializer)
    @action(detail=True, methods=["get"])
    def items(self, request, pk=None):
        """Active items this promotion's targets match, with the price under it (first 100)."""
        promotion = self.get_object()
        variants = matching_variants(promotion)
        rows = []
        for variant in variants[:MATCH_LIMIT]:
            discount = unit_discount(promotion, variant.effective_price)
            found = None
            if discount > 0:
                found = PromoPrice(promotion, discount, money(variant.effective_price) - discount)
            rows.append(_price_row(variant, found))
        return Response(MatchesSerializer({"count": variants.count(), "items": rows}).data)

    @extend_schema(
        parameters=[
            OpenApiParameter("variant", int, required=True),
            OpenApiParameter("at", str, description="ISO date-time (manager+); default now."),
        ],
        responses=PreviewSerializer,
    )
    @action(detail=False, methods=["get"], permission_classes=[IsStoreMember])
    def preview(self, request):
        """Price of one item after the best running promotion in the current branch."""
        variant_id = request.query_params.get("variant", "")
        variant = None
        if variant_id.isdigit():
            variant = (
                ProductVariant.objects.for_store(request.user.store_id)
                .select_related("product")
                .filter(pk=variant_id)
                .first()
            )
        if variant is None:
            raise BusinessError("Item not found.", "variant_not_found", status_code=status.HTTP_404_NOT_FOUND)
        at = None
        if request.query_params.get("at"):
            if not role_at_least(request.user.role, Role.MANAGER):
                raise BusinessError(
                    "Only a manager or the owner can check other dates.", "permission_denied", status_code=403
                )
            at = parse_datetime(request.query_params["at"])
            if at is None:
                raise BusinessError("Invalid date-time.", "bad_date", fields={"at": ["Use ISO format."]})
            if timezone.is_naive(at):
                at = timezone.make_aware(at)
        found = PromotionFinder(request.user.store_id, get_branch(request), at).best(variant)
        return Response(PreviewSerializer(_price_row(variant, found)).data)
