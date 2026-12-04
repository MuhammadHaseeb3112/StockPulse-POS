from django.contrib.auth.models import AnonymousUser
from django.test import TestCase
from rest_framework.test import APIRequestFactory

from apps.core.permissions import (
    IsCashier,
    IsManager,
    IsOwner,
    IsStoreMember,
    ReadAnyWriteManager,
    ReadAnyWriteOwner,
)
from apps.core.roles import Role, role_at_least
from apps.core.tests.factories import make_store, make_user


class RoleLadderTests(TestCase):
    def test_ladder(self):
        self.assertTrue(role_at_least(Role.OWNER, Role.MANAGER))
        self.assertTrue(role_at_least(Role.OWNER, Role.CASHIER))
        self.assertTrue(role_at_least(Role.MANAGER, Role.CASHIER))
        self.assertTrue(role_at_least(Role.MANAGER, Role.MANAGER))
        self.assertFalse(role_at_least(Role.CASHIER, Role.MANAGER))
        self.assertFalse(role_at_least(Role.MANAGER, Role.OWNER))
        self.assertFalse(role_at_least("", Role.CASHIER))
        self.assertFalse(role_at_least(None, Role.CASHIER))


class PermissionClassTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.store = make_store()
        cls.owner = make_user(cls.store, Role.OWNER)
        cls.manager = make_user(cls.store, Role.MANAGER)
        cls.cashier = make_user(cls.store, Role.CASHIER)

    def check(self, permission, user, method="get"):
        request = getattr(APIRequestFactory(), method)("/")
        request.user = user
        return permission().has_permission(request, None)

    def test_matrix(self):
        expected = {
            IsCashier: {"owner": True, "manager": True, "cashier": True},
            IsManager: {"owner": True, "manager": True, "cashier": False},
            IsOwner: {"owner": True, "manager": False, "cashier": False},
        }
        for permission, by_role in expected.items():
            for role, allowed in by_role.items():
                with self.subTest(permission=permission.__name__, role=role):
                    self.assertEqual(self.check(permission, getattr(self, role)), allowed)

    def test_read_any_write_manager(self):
        self.assertTrue(self.check(ReadAnyWriteManager, self.cashier, "get"))
        self.assertFalse(self.check(ReadAnyWriteManager, self.cashier, "post"))
        self.assertTrue(self.check(ReadAnyWriteManager, self.manager, "patch"))
        self.assertTrue(self.check(ReadAnyWriteManager, self.owner, "delete"))

    def test_read_any_write_owner(self):
        self.assertTrue(self.check(ReadAnyWriteOwner, self.manager, "get"))
        self.assertFalse(self.check(ReadAnyWriteOwner, self.manager, "post"))
        self.assertTrue(self.check(ReadAnyWriteOwner, self.owner, "post"))

    def test_anonymous_and_super_admin_are_not_members(self):
        from apps.accounts.models import User

        admin = User.objects.create_superuser("root", "root@example.com", "Root-pass-123")
        self.assertFalse(self.check(IsStoreMember, AnonymousUser()))
        self.assertFalse(self.check(IsStoreMember, admin))

    def test_inactive_store_blocks_everyone(self):
        self.store.is_active = False
        self.store.save()
        self.owner.refresh_from_db()
        self.assertFalse(self.check(IsOwner, self.owner))
        self.assertFalse(self.check(IsCashier, self.owner))

    def test_inactive_user_is_blocked(self):
        self.cashier.is_active = False
        self.assertFalse(self.check(IsCashier, self.cashier))
