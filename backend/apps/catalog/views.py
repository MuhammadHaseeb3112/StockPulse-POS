from django.db import IntegrityError, transaction
from django.db.models import Q
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.exceptions import BusinessError
from apps.core.permissions import IsManager, ReadAnyWriteManager, can_see_cost
from apps.core.tenancy import StoreScopedMixin, get_branch

from . import selectors, services
from .labels import build_labels
from .models import Brand, Category, Color, Product, ProductVariant, SizeSet, Unit
from .serializers import (
    AddVariantsSerializer,
    BrandSerializer,
    CategorySerializer,
    ColorSerializer,
    LabelRequestSerializer,
    LabelSheetSerializer,
    ProductCreateSerializer,
    ProductSerializer,
    ProductUpdateSerializer,
    SizeSetSerializer,
    UnitSerializer,
    VariantSerializer,
    VariantUpdateSerializer,
)

# ------------------------------------------------------------------ setup lists


class SetupViewSet(
    StoreScopedMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Units, size sets, colors, categories, brands. Everyone reads; manager/owner change. No delete."""

    permission_classes = [ReadAnyWriteManager]
    http_method_names = ["get", "post", "patch", "head", "options"]
    pagination_class = None
    search_fields = ["name"]

    def _check_name(self, serializer, instance=None):
        name = (serializer.validated_data.get("name") or "").strip()
        if not name and instance is None:
            raise BusinessError("Name is required.", "name_required", fields={"name": ["Required."]})
        if name:
            qs = self.queryset.model.objects.for_store(self.request.user.store_id).filter(name__iexact=name)
            if instance is not None:
                qs = qs.exclude(pk=instance.pk)
            if qs.exists():
                raise BusinessError(
                    "This name is already used.", "name_taken", fields={"name": ["Already used."]}
                )
            serializer.validated_data["name"] = name

    def _check_refs(self, data):
        store_id = self.request.user.store_id
        for field in ("parent", "default_unit", "default_size_set"):
            obj = data.get(field)
            if obj is not None and obj.store_id != store_id:
                raise BusinessError(
                    "Not found.", f"invalid_{field}", fields={field: ["Choose a valid option."]}
                )

    def perform_create(self, serializer):
        self._check_name(serializer)
        self._check_refs(serializer.validated_data)
        try:
            with transaction.atomic():
                super().perform_create(serializer)
        except IntegrityError as exc:
            raise BusinessError(
                "This name is already used.", "name_taken", fields={"name": ["Already used."]}
            ) from exc

    def perform_update(self, serializer):
        self._check_name(serializer, serializer.instance)
        self._check_refs(serializer.validated_data)
        serializer.save()


class UnitViewSet(SetupViewSet):
    queryset = Unit.objects.all()
    serializer_class = UnitSerializer

    def perform_update(self, serializer):
        services.check_unit_change(serializer.instance, serializer.validated_data)
        super().perform_update(serializer)


class SizeSetViewSet(SetupViewSet):
    queryset = SizeSet.objects.all()
    serializer_class = SizeSetSerializer

    def _check_name(self, serializer, instance=None):
        if "values" in serializer.validated_data:
            serializer.validated_data["values"] = services.clean_size_values(
                serializer.validated_data["values"]
            )
        super()._check_name(serializer, instance)


class ColorViewSet(SetupViewSet):
    queryset = Color.objects.all()
    serializer_class = ColorSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]


class CategoryViewSet(SetupViewSet):
    queryset = Category.objects.select_related("default_unit", "default_size_set")
    serializer_class = CategorySerializer


class BrandViewSet(SetupViewSet):
    queryset = Brand.objects.all()
    serializer_class = BrandSerializer


# --------------------------------------------------------------------- products


def _context(view, variant_ids=(), product_ids=None):
    ctx = view.get_serializer_context()
    ctx["stock_map"] = selectors.stock_map(variant_ids, get_branch(view.request))
    if product_ids is not None:
        ctx["locked_products"] = selectors.locked_product_ids(product_ids)
    return ctx


class ProductViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """
    Products with their variants and stock in the current branch (X-Branch-Id).
    Everyone reads (billing needs it); manager/owner create and change. No delete: set is_active false.
    """

    permission_classes = [ReadAnyWriteManager]
    serializer_class = ProductSerializer
    queryset = Product.objects.none()
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Product.objects.none()
        params = self.request.query_params
        qs = selectors.products_for_store(self.request.user.store_id)
        active = params.get("is_active")
        if active in ("true", "1"):
            qs = qs.filter(is_active=True)
        elif active in ("false", "0"):
            qs = qs.filter(is_active=False)
        if params.get("category"):
            qs = qs.filter(category_id=params["category"])
        if params.get("brand"):
            qs = qs.filter(brand_id=params["brand"])
        if params.get("q"):
            qs = selectors.search_products(qs, params["q"])
        if params.get("low_stock") in ("true", "1"):
            qs = selectors.low_stock_products(qs, get_branch(self.request))
        if params.get("cost_missing") in ("true", "1") and can_see_cost(self.request.user):
            qs = selectors.cost_missing_products(qs)
        return qs.order_by("-created_at", "-id")

    @extend_schema(
        parameters=[
            OpenApiParameter("q", str, description="Name, article, SKU or barcode"),
            OpenApiParameter("category", int),
            OpenApiParameter("brand", int),
            OpenApiParameter("is_active", bool),
            OpenApiParameter("low_stock", bool),
            OpenApiParameter("cost_missing", bool, description="Only for users who see cost"),
        ]
    )
    def list(self, request, *args, **kwargs):
        page = self.paginate_queryset(self.get_queryset())
        products = page if page is not None else list(self.get_queryset())
        variant_ids = [v.pk for p in products for v in p.variants.all()]
        ctx = _context(self, variant_ids, [p.pk for p in products])
        data = ProductSerializer(products, many=True, context=ctx).data
        return self.get_paginated_response(data) if page is not None else Response(data)

    def _detail(self, product, status_code=status.HTTP_200_OK):
        product = selectors.products_for_store(self.request.user.store_id).get(pk=product.pk)
        ctx = _context(self, [v.pk for v in product.variants.all()], [product.pk])
        return Response(ProductSerializer(product, context=ctx).data, status=status_code)

    def retrieve(self, request, *args, **kwargs):
        return self._detail(self.get_object())

    @extend_schema(request=ProductCreateSerializer, responses=ProductSerializer)
    def create(self, request, *args, **kwargs):
        serializer = ProductCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        product = services.create_product_with_variants(
            user=request.user, branch=get_branch(request), data=serializer.validated_data
        )
        return self._detail(product, status.HTTP_201_CREATED)

    @extend_schema(request=ProductUpdateSerializer, responses=ProductSerializer)
    def partial_update(self, request, *args, **kwargs):
        product = self.get_object()
        serializer = ProductUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        services.update_product(user=request.user, product=product, data=serializer.validated_data)
        return self._detail(product)

    @extend_schema(request=AddVariantsSerializer, responses=ProductSerializer)
    @action(detail=True, methods=["post"], url_path="add-variants")
    def add_variants(self, request, pk=None):
        product = self.get_object()
        serializer = AddVariantsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.add_variants(
            user=request.user,
            branch=get_branch(request),
            product=product,
            rows=serializer.validated_data["variants"],
        )
        return self._detail(product, status.HTTP_201_CREATED)


class VariantViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Variants with stock in the current branch. `?q=` search, `?product=`; PATCH by manager/owner."""

    permission_classes = [ReadAnyWriteManager]
    serializer_class = VariantSerializer
    queryset = ProductVariant.objects.none()
    http_method_names = ["get", "patch", "head", "options"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return ProductVariant.objects.none()
        params = self.request.query_params
        qs = ProductVariant.objects.for_store(self.request.user.store_id).select_related("product__unit")
        if params.get("product"):
            qs = qs.filter(product_id=params["product"])
        if params.get("q"):
            term = params["q"].strip()
            qs = qs.filter(
                Q(sku__icontains=term)
                | Q(barcode=term)
                | Q(product__name__icontains=term)
                | Q(product__article_no__icontains=term)
                | Q(color__icontains=term)
            )
        if params.get("is_active") in ("true", "1"):
            qs = qs.filter(is_active=True, product__is_active=True)
        return qs.order_by("product__name", "id")

    def _render(self, variants, many=True):
        items = variants if many else [variants]
        ctx = _context(self, [v.pk for v in items])
        return VariantSerializer(variants, many=many, context=ctx).data

    def list(self, request, *args, **kwargs):
        page = self.paginate_queryset(self.get_queryset())
        items = page if page is not None else list(self.get_queryset())
        data = self._render(items)
        return self.get_paginated_response(data) if page is not None else Response(data)

    def retrieve(self, request, *args, **kwargs):
        return Response(self._render(self.get_object(), many=False))

    @extend_schema(request=VariantUpdateSerializer, responses=VariantSerializer)
    def partial_update(self, request, *args, **kwargs):
        variant = self.get_object()
        serializer = VariantUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        variant = services.update_variant(user=request.user, variant=variant, data=serializer.validated_data)
        return Response(self._render(variant, many=False))

    @extend_schema(parameters=[OpenApiParameter("code", str, required=True)], responses=VariantSerializer)
    @action(detail=False, methods=["get"])
    def lookup(self, request):
        """Barcode or SKU scan → one active variant."""
        code = (request.query_params.get("code") or "").strip()
        if not code:
            raise BusinessError("Scan or type a code.", "code_required")
        qs = ProductVariant.objects.for_store(request.user.store_id).select_related("product__unit")
        variant = qs.filter(barcode=code).first() or qs.filter(sku__iexact=code).first()
        if variant is None:
            raise BusinessError("No item with this code.", "not_found", status_code=status.HTTP_404_NOT_FOUND)
        if not (variant.is_active and variant.product.is_active):
            raise BusinessError("This item is turned off.", "inactive_item")
        return Response(self._render(variant, many=False))


# ------------------------------------------------------------------ labels


class LabelsView(APIView):
    """Printable label data. Copies default to stock (pieces) or 1 (meter/yard)."""

    permission_classes = [IsManager]

    @extend_schema(request=LabelRequestSerializer, responses=LabelSheetSerializer)
    def post(self, request):
        data = LabelRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        lines = data.validated_data["lines"]
        sheet = build_labels(
            store=request.user.store,
            branch=get_branch(request),
            variant_ids=[line["variant"] for line in lines],
            product_ids=data.validated_data["products"],
            copies={line["variant"]: line["copies"] for line in lines if line.get("copies") is not None},
        )
        return Response(LabelSheetSerializer(sheet).data)
