from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.exceptions import BusinessError
from apps.core.permissions import IsCashier
from apps.core.tenancy import allowed_branches, get_branch
from apps.sales.models import Sale
from apps.sales.serializers import SaleSerializer

from . import services
from .models import Return, StoreCreditVoucher
from .serializers import (
    ExchangeSerializer,
    ReturnCreateSerializer,
    ReturnPreviewInSerializer,
    ReturnPreviewSerializer,
    ReturnSerializer,
    VoucherSerializer,
)


def _lines(validated):
    return [
        {"sale_item": i["sale_item"], "quantity": i["quantity"], "condition": i["condition"]}
        for i in validated["items"]
    ]


class ReturnViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Returns and exchanges. Everyone can return; late returns need a manager/owner."""

    permission_classes = [IsCashier]
    serializer_class = ReturnSerializer
    queryset = Return.objects.none()

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Return.objects.none()
        qs = Return.objects.for_store(self.request.user.store_id).select_related(
            "sale", "branch", "user", "refund_account", "voucher__customer", "exchange_sale"
        )
        if self.action == "list":
            qs = qs.filter(branch=get_branch(self.request))
            if self.request.query_params.get("sale"):
                qs = qs.filter(sale_id=self.request.query_params["sale"])
            return qs
        return qs.filter(branch__in=allowed_branches(self.request.user)).prefetch_related("items__sale_item")

    @extend_schema(request=ReturnPreviewInSerializer, responses=ReturnPreviewSerializer)
    @action(detail=False, methods=["post"])
    def preview(self, request):
        data = ReturnPreviewInSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        plan = services.preview(
            user=request.user, sale_id=data.validated_data["sale"], items=_lines(data.validated_data)
        )
        return Response(ReturnPreviewSerializer(plan).data)

    @extend_schema(request=ReturnCreateSerializer, responses={201: ReturnSerializer})
    def create(self, request):
        data = ReturnCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        v = data.validated_data
        ret = services.create_return(
            user=request.user,
            branch=get_branch(request),
            sale_id=v["sale"],
            items=_lines(v),
            refund_method=v["refund_method"],
            refund_account=v.get("refund_account"),
            reason=v["reason"],
        )
        return Response(
            ReturnSerializer(self.get_queryset().get(pk=ret.pk)).data, status=status.HTTP_201_CREATED
        )

    @extend_schema(
        request=ExchangeSerializer,
        responses={
            201: inline_serializer("ExchangeResult", {"return": ReturnSerializer(), "sale": SaleSerializer()})
        },
    )
    @action(detail=False, methods=["post"])
    def exchange(self, request):
        data = ExchangeSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        v = data.validated_data
        new_sale = {
            **v["new_sale"],
            "items": [
                {"variant": i["variant"], "quantity": i["quantity"], "manual_discount": i["manual_discount"]}
                for i in v["new_sale"]["items"]
            ],
        }
        ret, sale = services.exchange(
            user=request.user,
            branch=get_branch(request),
            sale_id=v["sale"],
            items=_lines(v),
            new_sale=new_sale,
            refund_method=v["refund_method"],
            refund_account=v.get("refund_account"),
            reason=v["reason"],
        )
        return Response(
            {
                "return": ReturnSerializer(self.get_queryset().get(pk=ret.pk)).data,
                "sale": SaleSerializer(Sale.objects.get(pk=sale.pk)).data,
            },
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(responses=VoucherSerializer)
    @action(detail=False, methods=["get"], url_path=r"vouchers/(?P<code>[^/]+)")
    def voucher(self, request, code=None):
        found = StoreCreditVoucher.objects.for_store(request.user.store_id).select_related("customer")
        voucher = found.filter(code=code.strip().upper()).first()
        if voucher is None:
            raise BusinessError(
                "Voucher not found.", "voucher_not_found", status_code=status.HTTP_404_NOT_FOUND
            )
        return Response(VoucherSerializer(voucher).data)
