"""Staff management rules: owner manages managers + cashiers, manager manages own-branch cashiers."""

from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.core.roles import Role
from apps.core.tests.factories import api_client_for, make_branch, make_store, make_user

URL = "/api/v1/auth/users/"


class StaffTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.store = make_store("Faran")
        cls.main = make_branch(cls.store, "MAIN")
        cls.bazar = make_branch(cls.store, "BAZAR")
        cls.owner = make_user(cls.store, Role.OWNER, username="owner")
        cls.manager = make_user(cls.store, Role.MANAGER, branches=[cls.main], username="mgr")
        cls.cashier_main = make_user(cls.store, Role.CASHIER, branches=[cls.main], username="c_main")
        cls.cashier_bazar = make_user(cls.store, Role.CASHIER, branches=[cls.bazar], username="c_bazar")
        cls.other_store = make_store("Other")
        cls.other_branch = make_branch(cls.other_store, "MAIN")
        cls.stranger = make_user(
            cls.other_store, Role.CASHIER, branches=[cls.other_branch], username="stranger"
        )


class ListTests(StaffTestCase):
    def usernames(self, user):
        response = api_client_for(user).get(URL)
        self.assertEqual(response.status_code, 200)
        return {row["username"] for row in response.json()["results"]}

    def test_owner_sees_whole_store_only(self):
        self.assertEqual(self.usernames(self.owner), {"owner", "mgr", "c_main", "c_bazar"})

    def test_manager_sees_self_and_own_branch_cashiers(self):
        self.assertEqual(self.usernames(self.manager), {"mgr", "c_main"})

    def test_cashier_cannot_open_staff(self):
        response = api_client_for(self.cashier_main).get(URL)
        self.assertEqual(response.status_code, 403)

    def test_other_store_user_is_not_found(self):
        response = api_client_for(self.owner).get(f"{URL}{self.stranger.pk}/")
        self.assertEqual(response.status_code, 404)


class CreateTests(StaffTestCase):
    def create(self, actor, **data):
        payload = {"username": "newbie", "role": "cashier", "branches": [self.main.id], **data}
        return api_client_for(actor).post(URL, payload, format="json")

    def test_owner_creates_manager_with_temporary_password(self):
        response = self.create(self.owner, role="manager", branches=[self.main.id, self.bazar.id])
        self.assertEqual(response.status_code, 201, response.json())
        body = response.json()
        password = body["temporary_password"]
        user = User.objects.get(username="newbie")
        self.assertEqual(user.store_id, self.store.id)
        self.assertEqual(user.role, "manager")
        self.assertTrue(user.must_change_password)
        self.assertTrue(user.check_password(password))
        self.assertEqual(sorted(body["user"]["branches"]), sorted([self.main.id, self.bazar.id]))
        self.assertEqual(user.default_branch_id, self.main.id)

    def test_nobody_creates_an_owner(self):
        response = self.create(self.owner, role="owner")
        self.assertEqual(response.status_code, 400)

    def test_manager_creates_cashier_in_own_branch(self):
        response = self.create(self.manager)
        self.assertEqual(response.status_code, 201, response.json())

    def test_manager_cannot_create_manager(self):
        response = self.create(self.manager, role="manager")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "role_not_allowed")

    def test_manager_cannot_use_other_branch(self):
        response = self.create(self.manager, branches=[self.bazar.id])
        self.assertEqual(response.json()["code"], "branch_not_allowed")

    def test_branch_of_other_store_is_refused(self):
        response = self.create(self.owner, branches=[self.other_branch.id])
        self.assertEqual(response.json()["code"], "branch_not_allowed")

    def test_username_taken_case_insensitive(self):
        response = self.create(self.owner, username="C_MAIN")
        self.assertEqual(response.json()["code"], "username_taken")

    def test_default_branch_must_be_chosen(self):
        response = self.create(self.owner, default_branch=self.bazar.id)
        self.assertEqual(response.json()["code"], "invalid_default_branch")

    def test_branches_required(self):
        response = self.create(self.owner, branches=[])
        self.assertEqual(response.status_code, 400)


class UpdateTests(StaffTestCase):
    def patch(self, actor, target, **data):
        return api_client_for(actor).patch(f"{URL}{target.pk}/", data, format="json")

    def test_owner_promotes_cashier(self):
        response = self.patch(self.owner, self.cashier_bazar, role="manager")
        self.assertEqual(response.status_code, 200, response.json())
        self.assertEqual(response.json()["role"], "manager")

    def test_manager_cannot_change_role(self):
        response = self.patch(self.manager, self.cashier_main, role="manager")
        self.assertEqual(response.status_code, 403)

    def test_manager_edits_own_branch_cashier(self):
        response = self.patch(self.manager, self.cashier_main, first_name="Bilal")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["first_name"], "Bilal")

    def test_manager_cannot_touch_other_branch_cashier(self):
        response = self.patch(self.manager, self.cashier_bazar, first_name="X")
        self.assertEqual(response.status_code, 404)  # not even visible

    def test_nobody_changes_the_owner(self):
        response = self.patch(self.owner, self.owner, role="manager")
        self.assertEqual(response.json()["code"], "cannot_change_self")

    def test_deactivate_ends_sessions(self):
        client = api_client_for(self.cashier_main)
        self.assertEqual(client.get("/api/v1/auth/me/").status_code, 200)
        response = self.patch(self.owner, self.cashier_main, is_active=False)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(client.get("/api/v1/auth/me/").status_code, 401)

    def test_cannot_deactivate_self(self):
        response = self.patch(self.manager, self.manager, is_active=False)
        self.assertEqual(response.json()["code"], "cannot_change_self")

    def test_change_branches_moves_default(self):
        self.cashier_main.default_branch = self.main
        self.cashier_main.save()
        response = self.patch(self.owner, self.cashier_main, branches=[self.bazar.id])
        self.assertEqual(response.status_code, 200)
        self.cashier_main.refresh_from_db()
        self.assertEqual(self.cashier_main.default_branch_id, self.bazar.id)

    def test_no_delete(self):
        response = api_client_for(self.owner).delete(f"{URL}{self.cashier_main.pk}/")
        self.assertEqual(response.status_code, 405)
        self.assertTrue(User.objects.filter(pk=self.cashier_main.pk).exists())


class ResetPasswordTests(StaffTestCase):
    def test_owner_resets_cashier_password(self):
        response = api_client_for(self.owner).post(f"{URL}{self.cashier_main.pk}/reset-password/")
        self.assertEqual(response.status_code, 200)
        password = response.json()["temporary_password"]
        self.cashier_main.refresh_from_db()
        self.assertTrue(self.cashier_main.must_change_password)
        self.assertTrue(self.cashier_main.check_password(password))
        login = APIClient().post(
            "/api/v1/auth/login/", {"username": "c_main", "password": password}, format="json"
        )
        self.assertTrue(login.json()["must_change_password"])

    def test_cannot_reset_own_password_here(self):
        response = api_client_for(self.manager).post(f"{URL}{self.manager.pk}/reset-password/")
        self.assertEqual(response.json()["code"], "cannot_change_self")

    def test_manager_cannot_reset_owner(self):
        response = api_client_for(self.manager).post(f"{URL}{self.owner.pk}/reset-password/")
        self.assertEqual(response.status_code, 404)


class TemporaryPasswordFormatTests(TestCase):
    def test_format(self):
        from apps.accounts.services import generate_temporary_password

        password = generate_temporary_password()
        self.assertRegex(password, r"^[a-z]{4}-[2-9]{4}-[a-z]{4}$")
        self.assertNotRegex(password, r"[01oli]")
