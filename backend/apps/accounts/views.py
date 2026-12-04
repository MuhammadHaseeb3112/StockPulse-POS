from django.db.models import Prefetch
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from apps.core.exceptions import BusinessError
from apps.core.permissions import IsManager

from . import services
from .models import User, UserBranch
from .serializers import (
    ChangePasswordSerializer,
    LoginSerializer,
    LogoutSerializer,
    MeSerializer,
    MeUpdateSerializer,
    RefreshSerializer,
    StaffCreateSerializer,
    StaffSerializer,
    StaffUpdateSerializer,
)

_UNSET = services._UNSET


class LoginView(TokenObtainPairView):
    """`{username, password}` → `{access, refresh, must_change_password}`."""

    serializer_class = LoginSerializer
    throttle_scope = "login"


class RefreshView(TokenRefreshView):
    serializer_class = RefreshSerializer


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def _user(self, request):
        return User.objects.select_related("store").get(pk=request.user.pk)

    @extend_schema(responses=MeSerializer)
    def get(self, request):
        return Response(MeSerializer(self._user(request)).data)

    @extend_schema(request=MeUpdateSerializer, responses=MeSerializer)
    def patch(self, request):
        serializer = MeUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        services.update_staff(
            actor=request.user,
            user=request.user,
            first_name=data.get("first_name", _UNSET),
            last_name=data.get("last_name", _UNSET),
            phone=data.get("phone", _UNSET),
            default_branch_id=data.get("default_branch", _UNSET),
        )
        return Response(MeSerializer(self._user(request)).data)


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=ChangePasswordSerializer,
        responses=inline_serializer(
            "Tokens", {"access": serializers.CharField(), "refresh": serializers.CharField()}
        ),
    )
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        tokens = services.change_password(user=request.user, **serializer.validated_data)
        return Response(tokens)


class LogoutView(APIView):
    """Ends this session: the refresh token can no longer be used."""

    permission_classes = [IsAuthenticated]

    @extend_schema(request=LogoutSerializer, responses={204: None})
    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            token = RefreshToken(serializer.validated_data["refresh"])
            if str(token.get("user_id")) != str(request.user.pk):
                raise BusinessError("This token does not belong to you.", "invalid_token")
            token.blacklist()
        except TokenError:
            pass  # already expired or used: the session is over anyway
        return Response(status=status.HTTP_204_NO_CONTENT)


class StaffViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    """
    Staff management. Owner: managers and cashiers. Manager: cashiers in own branches.
    Users are never deleted; send `is_active: false` instead.
    """

    permission_classes = [IsManager]
    serializer_class = StaffSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]
    filterset_fields = ["role", "is_active"]
    search_fields = ["username", "first_name", "last_name", "phone"]
    ordering_fields = ["username", "first_name", "role", "date_joined"]
    ordering = ["role", "username"]

    queryset = User.objects.none()  # for the API schema; real rows come from get_queryset()

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return User.objects.none()
        qs = services.manageable_users(self.request.user)
        qs = qs.prefetch_related(
            Prefetch("branch_links", queryset=UserBranch.objects.only("user_id", "branch_id"))
        )
        return qs.order_by(*self.ordering)

    @extend_schema(
        request=StaffCreateSerializer,
        responses=inline_serializer(
            "StaffCreated", {"user": StaffSerializer(), "temporary_password": serializers.CharField()}
        ),
    )
    def create(self, request, *args, **kwargs):
        serializer = StaffCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user, password = services.create_staff(
            actor=request.user,
            username=data["username"],
            role=data["role"],
            branch_ids=data["branches"],
            first_name=data["first_name"],
            last_name=data["last_name"],
            phone=data["phone"],
            default_branch_id=data["default_branch"],
        )
        return Response(
            {"user": StaffSerializer(user).data, "temporary_password": password},
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(request=StaffUpdateSerializer, responses=StaffSerializer)
    def partial_update(self, request, *args, **kwargs):
        user = self.get_object()
        serializer = StaffUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = services.update_staff(
            actor=request.user,
            user=user,
            first_name=data.get("first_name", _UNSET),
            last_name=data.get("last_name", _UNSET),
            phone=data.get("phone", _UNSET),
            role=data.get("role", _UNSET),
            branch_ids=data.get("branches", _UNSET),
            default_branch_id=data.get("default_branch", _UNSET),
            is_active=data.get("is_active", _UNSET),
        )
        return Response(StaffSerializer(user).data)

    @extend_schema(
        request=None,
        responses=inline_serializer("TemporaryPassword", {"temporary_password": serializers.CharField()}),
    )
    @action(detail=True, methods=["post"], url_path="reset-password")
    def reset_password(self, request, pk=None):
        user = self.get_object()
        password = services.reset_password(actor=request.user, user=user)
        return Response({"temporary_password": password})
