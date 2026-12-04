from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import TestCase

from apps.accounts.models import User, UserBranch
from apps.core.roles import Role
from apps.core.tests.factories import make_branch, make_store, make_user


class UserModelTests(TestCase):
    def setUp(self):
        self.store = make_store()
        self.other = make_store()
        self.branch = make_branch(self.store, "MAIN")

    def test_store_user_needs_role(self):
        user = User(username="x", store=self.store)
        with self.assertRaises(ValidationError):
            user.full_clean()

    def test_role_needs_store(self):
        user = User(username="x", role=Role.CASHIER)
        with self.assertRaises(ValidationError):
            user.full_clean()

    def test_default_branch_must_be_same_store(self):
        foreign = make_branch(self.other, "MAIN")
        user = User(username="x", store=self.store, role=Role.CASHIER, default_branch=foreign)
        user.set_password("Test-pass-123")
        with self.assertRaises(ValidationError):
            user.full_clean()

    def test_has_role(self):
        manager = make_user(self.store, Role.MANAGER)
        self.assertTrue(manager.has_role(Role.CASHIER))
        self.assertTrue(manager.has_role(Role.MANAGER))
        self.assertFalse(manager.has_role(Role.OWNER))

    def test_user_branch_unique_and_same_store(self):
        user = make_user(self.store, Role.CASHIER, branches=[self.branch])
        with self.assertRaises(IntegrityError):
            UserBranch.objects.create(user=user, branch=self.branch)

    def test_user_branch_other_store_fails_validation(self):
        user = make_user(self.store, Role.CASHIER)
        link = UserBranch(user=user, branch=make_branch(self.other, "X"))
        with self.assertRaises(ValidationError):
            link.full_clean()

    def test_branch_code_unique_per_store(self):
        make_branch(self.other, "MAIN")  # same code in another store is fine
        with self.assertRaises(IntegrityError):
            make_branch(self.store, "main")  # saved as MAIN
