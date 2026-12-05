from django.conf import settings
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers, status
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer, TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from apps.core.exceptions import BusinessError
from apps.core.permissions import can_give_credit, can_see_cost
from apps.core.roles import Role, role_at_least
from apps.core.tenancy import allowed_branches
from apps.tenants.serializers import BranchMiniSerializer, StoreSerializer

from . import lockout
from .authentication import check_token_still_valid, check_user_can_use_app
from .models import User

# ------------------------------------------------------------------------ login


class LoginSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        username = attrs.get(self.username_field, "")
        # On the public demo the shared demo logins must always work, so only the per-IP rate
        # limit applies there; real stores lock a username after too many wrong passwords.
        use_lockout = not settings.DEMO_MODE
        if use_lockout and lockout.is_locked("api", username=username):
            raise BusinessError(
                lockout.LOCKED_MESSAGE, lockout.LOCKED_CODE, status_code=status.HTTP_429_TOO_MANY_REQUESTS
            )
        try:
            data = super().validate(attrs)
        except AuthenticationFailed:
            if use_lockout:
                lockout.record_failure("api", username=username)
            raise
        if use_lockout:
            lockout.reset("api", username=username)
        check_user_can_use_app(self.user)
        data["must_change_password"] = self.user.must_change_password
        return data


class RefreshSerializer(TokenRefreshSerializer):
    def validate(self, attrs):
        from rest_framework_simplejwt.exceptions import InvalidToken, TokenError

        try:
            token = RefreshToken(attrs["refresh"])
        except TokenError as exc:
            raise InvalidToken(exc.args[0]) from exc
        user = User.objects.select_related("store").filter(pk=token.get("user_id")).first()
        if user is not None:
            check_user_can_use_app(user)
            check_token_still_valid(user, token.get("iat"))
        return super().validate(attrs)


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(trim_whitespace=False)
    new_password = serializers.CharField(trim_whitespace=False, min_length=8)


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()


# --------------------------------------------------------------------------- me


class MeSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)
    store = StoreSerializer(read_only=True)
    branches = serializers.SerializerMethodField()
    permissions = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "first_name",
            "last_name",
            "full_name",
            "email",
            "phone",
            "role",
            "must_change_password",
            "default_branch",
            "store",
            "branches",
            "permissions",
        ]

    @extend_schema_field(BranchMiniSerializer(many=True))
    def get_branches(self, user):
        return BranchMiniSerializer(allowed_branches(user), many=True).data

    @extend_schema_field(
        serializers.DictField(child=serializers.BooleanField(), help_text="What this user may do.")
    )
    def get_permissions(self, user):
        return {
            "is_owner": user.role == Role.OWNER,
            "is_manager": role_at_least(user.role, Role.MANAGER),
            "can_see_cost": can_see_cost(user),
            "can_give_credit": can_give_credit(user),
            "can_manage_staff": role_at_least(user.role, Role.MANAGER),
            "can_edit_store": user.role == Role.OWNER,
        }


class MeUpdateSerializer(serializers.Serializer):
    """What a user may change on their own profile."""

    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True)
    default_branch = serializers.IntegerField(required=False)


# ------------------------------------------------------------------------ staff


class StaffSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)
    branches = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "first_name",
            "last_name",
            "full_name",
            "phone",
            "role",
            "is_active",
            "must_change_password",
            "branches",
            "default_branch",
            "last_login",
            "date_joined",
        ]
        read_only_fields = fields

    @extend_schema_field(serializers.ListField(child=serializers.IntegerField()))
    def get_branches(self, user):
        if user.role == Role.OWNER:
            return list(allowed_branches(user).values_list("id", flat=True))
        return sorted(link.branch_id for link in user.branch_links.all())


class StaffCreateSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True, default="")
    role = serializers.ChoiceField(choices=[Role.MANAGER, Role.CASHIER])
    branches = serializers.ListField(child=serializers.IntegerField(), allow_empty=False)
    default_branch = serializers.IntegerField(required=False, allow_null=True, default=None)


class StaffUpdateSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True)
    role = serializers.ChoiceField(choices=[Role.MANAGER, Role.CASHIER], required=False)
    branches = serializers.ListField(child=serializers.IntegerField(), allow_empty=False, required=False)
    default_branch = serializers.IntegerField(required=False)
    is_active = serializers.BooleanField(required=False)
