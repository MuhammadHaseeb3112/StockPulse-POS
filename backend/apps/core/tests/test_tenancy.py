"""
Tenant isolation and branch selection. Store A must never see or change store B data.
"""

from django.test import TestCase
from rest_framework import generics, serializers
from rest_framework.test import APIRequestFactory, force_authenticate

from apps.core.exceptions import BusinessError
from apps.core.permissions import ReadAnyWriteManager
from apps.core.roles import Role
from apps.core.tenancy import StoreScopedMixin, allowed_branches, get_branch
from apps.core.tests.factories import make_branch, make_store, make_user
from apps.tenants.models import Branch


class BranchSerializer(serializers.ModelSerializer):
    class Meta:
        model = Branch
        fields = ["id", "name", "code", "store"]
        read_only_fields = ["store"]


class BranchListCreate(StoreScopedMixin, generics.ListCreateAPIView):
    """Test-only view: a TenantModel list/create using the mixin."""

    queryset = Branch.objects.all()
    serializer_class = BranchSerializer
    permission_classes = [ReadAnyWriteManager]
    pagination_class = None


class BranchDetail(StoreScopedMixin, generics.RetrieveUpdateAPIView):
    queryset = Branch.objects.all()
    serializer_class = BranchSerializer
    permission_classes = [ReadAnyWriteManager]


class StoreScopedMixinTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.store_a = make_store("Store A")
        cls.store_b = make_store("Store B")
        cls.a_main = make_branch(cls.store_a, "MAIN")
        cls.b_main = make_branch(cls.store_b, "MAIN")
        cls.a_manager = make_user(cls.store_a, Role.MANAGER, branches=[cls.a_main])
        cls.factory = APIRequestFactory()

    def call(self, view, method, user, data=None, **kwargs):
        request = getattr(self.factory, method)("/", data, format="json")
        force_authenticate(request, user=user)
        return view.as_view()(request, **kwargs)

    def test_list_shows_only_own_store(self):
        response = self.call(BranchListCreate, "get", self.a_manager)
        self.assertEqual(response.status_code, 200)
        self.assertEqual([row["id"] for row in response.data], [self.a_main.id])

    def test_create_sets_store_from_user_not_client(self):
        response = self.call(
            BranchListCreate,
            "post",
            self.a_manager,
            {"name": "Bazar", "code": "baz", "store": self.store_b.id},
        )
        self.assertEqual(response.status_code, 201, response.data)
        branch = Branch.objects.get(pk=response.data["id"])
        self.assertEqual(branch.store_id, self.store_a.id)
        self.assertEqual(branch.code, "BAZ")

    def test_other_store_row_is_not_found(self):
        response = self.call(BranchDetail, "get", self.a_manager, pk=self.b_main.pk)
        self.assertEqual(response.status_code, 404)
        response = self.call(BranchDetail, "patch", self.a_manager, {"name": "Hacked"}, pk=self.b_main.pk)
        self.assertEqual(response.status_code, 404)
        self.b_main.refresh_from_db()
        self.assertNotEqual(self.b_main.name, "Hacked")

    def test_for_store_queryset(self):
        self.assertEqual(list(Branch.objects.for_store(self.store_b)), [self.b_main])
        self.assertEqual(list(Branch.objects.for_store(self.store_b.id)), [self.b_main])


class GetBranchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.store = make_store()
        cls.other_store = make_store()
        cls.main = make_branch(cls.store, "MAIN")
        cls.bazar = make_branch(cls.store, "BAZAR")
        cls.closed = make_branch(cls.store, "OLD", is_active=False)
        cls.foreign = make_branch(cls.other_store, "MAIN")
        cls.owner = make_user(cls.store, Role.OWNER)
        cls.cashier = make_user(cls.store, Role.CASHIER, branches=[cls.main])
        cls.manager = make_user(cls.store, Role.MANAGER, branches=[cls.main, cls.bazar])

    def request(self, user, branch_id=None):
        headers = {"HTTP_X_BRANCH_ID": str(branch_id)} if branch_id is not None else {}
        request = APIRequestFactory().get("/", **headers)
        request.user = user
        return request

    def assertCode(self, request, code, status=None):
        with self.assertRaises(BusinessError) as ctx:
            get_branch(request)
        self.assertEqual(ctx.exception.code, code)
        if status:
            self.assertEqual(ctx.exception.status_code, status)

    def test_header_selects_allowed_branch(self):
        self.assertEqual(get_branch(self.request(self.manager, self.bazar.id)), self.bazar)

    def test_owner_can_use_any_branch_of_store(self):
        self.assertEqual(get_branch(self.request(self.owner, self.bazar.id)), self.bazar)

    def test_branch_not_in_user_list_is_blocked(self):
        self.assertCode(self.request(self.cashier, self.bazar.id), "branch_not_allowed", 403)

    def test_other_store_branch_is_blocked_even_for_owner(self):
        self.assertCode(self.request(self.owner, self.foreign.id), "branch_not_allowed", 403)

    def test_inactive_branch_is_blocked(self):
        self.assertCode(self.request(self.owner, self.closed.id), "branch_not_allowed", 403)

    def test_bad_header(self):
        self.assertCode(self.request(self.owner, "abc"), "invalid_branch")

    def test_single_branch_is_used_without_header(self):
        self.assertEqual(get_branch(self.request(self.cashier)), self.main)

    def test_default_branch_is_used_without_header(self):
        self.manager.default_branch = self.bazar
        self.manager.save()
        self.assertEqual(get_branch(self.request(self.manager)), self.bazar)

    def test_choice_needed_when_many_branches_and_no_default(self):
        self.assertCode(self.request(self.owner), "branch_required")

    def test_default_branch_not_allowed_is_ignored(self):
        # Default points to a branch the cashier lost access to: fall back to the only allowed one.
        self.cashier.default_branch = self.bazar
        self.cashier.save()
        self.assertEqual(get_branch(self.request(self.cashier)), self.main)

    def test_super_admin_has_no_branch(self):
        from apps.accounts.models import User

        admin = User.objects.create_superuser("root", "root@example.com", "Root-pass-123")
        self.assertCode(self.request(admin), "no_store", 403)

    def test_result_is_cached_on_request(self):
        request = self.request(self.manager, self.main.id)
        first = get_branch(request)
        with self.assertNumQueries(0):
            self.assertIs(get_branch(request), first)

    def test_allowed_branches(self):
        self.assertEqual(set(allowed_branches(self.owner)), {self.main, self.bazar})
        self.assertEqual(set(allowed_branches(self.cashier)), {self.main})
