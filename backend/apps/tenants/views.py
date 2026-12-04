from drf_spectacular.utils import extend_schema
from rest_framework import mixins, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import ReadAnyWriteOwner
from apps.core.roles import Role
from apps.core.tenancy import StoreScopedMixin, allowed_branches

from . import services
from .models import Branch, PaymentAccount, Store
from .serializers import BranchSerializer, PaymentAccountSerializer, StoreSerializer


class StoreView(APIView):
    """The user's own store and its settings. Everyone reads; only the owner changes."""

    permission_classes = [ReadAnyWriteOwner]

    def _store(self, request):
        return Store.objects.get(pk=request.user.store_id)

    @extend_schema(responses=StoreSerializer)
    def get(self, request):
        return Response(StoreSerializer(self._store(request)).data)

    @extend_schema(request=StoreSerializer, responses=StoreSerializer)
    def patch(self, request):
        serializer = StoreSerializer(self._store(request), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class BranchViewSet(
    StoreScopedMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Owner sees and changes every branch. Others see only their allowed branches."""

    queryset = Branch.objects.all()
    serializer_class = BranchSerializer
    permission_classes = [ReadAnyWriteOwner]
    http_method_names = ["get", "post", "patch", "head", "options"]
    pagination_class = None
    filterset_fields = ["is_active"]

    def get_queryset(self):
        user = self.request.user
        if user.role == Role.OWNER:
            return super().get_queryset()
        return allowed_branches(user)

    def perform_create(self, serializer):
        serializer.instance = services.create_branch(
            store_id=self.request.user.store_id, **serializer.validated_data
        )

    def perform_update(self, serializer):
        serializer.instance = services.update_branch(branch=serializer.instance, **serializer.validated_data)


class PaymentAccountViewSet(
    StoreScopedMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Store accounts for non-cash payments. Everyone reads (billing needs them); owner changes."""

    queryset = PaymentAccount.objects.all()
    serializer_class = PaymentAccountSerializer
    permission_classes = [ReadAnyWriteOwner]
    http_method_names = ["get", "post", "patch", "head", "options"]
    pagination_class = None
    filterset_fields = ["is_active", "account_type"]
