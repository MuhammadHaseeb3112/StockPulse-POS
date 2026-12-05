"""Store type (clothing / footwear / both): seeding, Super Admin only, labels data in the API."""

from types import SimpleNamespace

from django.contrib.admin.sites import site
from django.test import RequestFactory, TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.catalog.models import SizeSet, Unit
from apps.core.exceptions import BusinessError
from apps.core.roles import Role
from apps.core.tests.factories import api_client_for, make_branch, make_store, make_user
from apps.tenants.models import Store, StoreType
from apps.tenants.services import create_store_with_owner

CLOTHING_SETS = {"Shirt sizes", "Pant waist", "Kids age", "Fabric width"}
SHOE_SETS = {"Men shoes (UK)", "Women shoes (UK)", "Kids shoes", "Shoes (EU)"}


def units_of(store):
    return set(Unit.objects.filter(store=store).values_list("short_name", flat=True))


def size_sets_of(store):
    return set(SizeSet.objects.filter(store=store).values_list("name", flat=True))


class SeedByTypeTests(TestCase):
    def test_default_is_clothing(self):
        store, *_ = create_store_with_owner(store_name="Cloth House", owner_username="cloth")
        self.assertEqual(store.store_type, StoreType.CLOTHING)
        self.assertEqual(units_of(store), {"pc", "m", "yd"})
        self.assertEqual(size_sets_of(store), CLOTHING_SETS)

    def test_footwear_gets_piece_and_shoe_sizes_only(self):
        store, *_ = create_store_with_owner(
            store_name="Bata Corner", owner_username="shoes", store_type=StoreType.FOOTWEAR
        )
        self.assertEqual(units_of(store), {"pc"})
        self.assertFalse(Unit.objects.get(store=store).allow_decimal)
        self.assertEqual(size_sets_of(store), SHOE_SETS)
        men = SizeSet.objects.get(store=store, name="Men shoes (UK)")
        self.assertEqual(men.values, ["6", "7", "8", "9", "10", "11"])

    def test_both_gets_everything(self):
        store, *_ = create_store_with_owner(
            store_name="Family Mart", owner_username="both", store_type=StoreType.BOTH
        )
        self.assertEqual(units_of(store), {"pc", "m", "yd"})
        self.assertEqual(size_sets_of(store), CLOTHING_SETS | SHOE_SETS)

    def test_invalid_type_is_refused(self):
        with self.assertRaises(BusinessError) as ctx:
            create_store_with_owner(store_name="X", owner_username="x", store_type="toys")
        self.assertEqual(ctx.exception.code, "invalid_store_type")
        self.assertFalse(Store.objects.filter(name="X").exists())


class AdminStoreTypeTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("root", "r@x.com", "Root-pass-123")
        self.client.force_login(self.admin)

    def test_create_with_owner_form_has_type(self):
        url = reverse("admin:tenants_store_create_with_owner")
        self.assertContains(self.client.get(url), 'name="store_type"')
        self.client.post(
            url,
            {
                "store_name": "Shoe Palace",
                "store_type": "footwear",
                "branch_name": "Main",
                "branch_code": "MAIN",
                "owner_username": "palace",
            },
        )
        store = Store.objects.get(name="Shoe Palace")
        self.assertEqual(store.store_type, StoreType.FOOTWEAR)
        self.assertEqual(units_of(store), {"pc"})

    def test_changelist_filters_by_type(self):
        make_store("Cloth One")
        Store.objects.create(name="Shoe One", store_type=StoreType.FOOTWEAR)
        page = self.client.get(reverse("admin:tenants_store_changelist") + "?store_type__exact=footwear")
        self.assertContains(page, "Shoe One")
        self.assertNotContains(page, "Cloth One")

    def test_changing_type_adds_missing_defaults_and_keeps_old_data(self):
        store = Store.objects.create(name="Grows", store_type=StoreType.FOOTWEAR)
        own = SizeSet.objects.create(store=store, name="My sizes", values=["40", "41"])
        store.store_type = StoreType.BOTH
        model_admin = site._registry[Store]
        request = RequestFactory().post("/")
        request.user = self.admin
        model_admin.save_model(request, store, SimpleNamespace(changed_data=["store_type"]), change=True)
        self.assertEqual(units_of(store), {"pc", "m", "yd"})
        self.assertEqual(size_sets_of(store), CLOTHING_SETS | SHOE_SETS | {"My sizes"})
        own.refresh_from_db()
        self.assertEqual(own.values, ["40", "41"])


class StoreTypeApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.store = Store.objects.create(name="Shoes", store_type=StoreType.FOOTWEAR)
        cls.branch = make_branch(cls.store, "MAIN")
        cls.owner = make_user(cls.store, Role.OWNER)
        cls.cashier = make_user(cls.store, Role.CASHIER, branches=[cls.branch])

    def test_everyone_reads_type(self):
        for user in (self.owner, self.cashier):
            client = api_client_for(user)
            self.assertEqual(client.get("/api/v1/store/").json()["store_type"], "footwear")
            self.assertEqual(client.get("/api/v1/auth/me/").json()["store"]["store_type"], "footwear")

    def test_owner_cannot_change_type(self):
        response = api_client_for(self.owner).patch(
            "/api/v1/store/", {"store_type": "clothing"}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.store.refresh_from_db()
        self.assertEqual(self.store.store_type, StoreType.FOOTWEAR)
