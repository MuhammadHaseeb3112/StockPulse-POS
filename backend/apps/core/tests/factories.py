"""Small helpers to build test data. No extra libraries needed."""

from itertools import count

from apps.accounts.models import User, UserBranch
from apps.core.roles import Role
from apps.tenants.models import Branch, Store

_seq = count(1)


def make_store(name=None, **kwargs) -> Store:
    return Store.objects.create(name=name or f"Store {next(_seq)}", **kwargs)


def make_branch(store, code=None, **kwargs) -> Branch:
    n = next(_seq)
    return Branch.objects.create(
        store=store, name=kwargs.pop("name", f"Branch {n}"), code=code or f"B{n}", **kwargs
    )


def make_user(store, role=Role.CASHIER, branches=(), default_branch=None, **kwargs) -> User:
    user = User.objects.create_user(
        username=kwargs.pop("username", f"user{next(_seq)}"),
        password=kwargs.pop("password", "Test-pass-123"),
        store=store,
        role=role,
        default_branch=default_branch,
        **kwargs,
    )
    for branch in branches:
        UserBranch.objects.create(user=user, branch=branch)
    return user


def api_client_for(user):
    """APIClient logged in as `user` with a real JWT (goes through StockPulse authentication)."""
    from rest_framework.test import APIClient
    from rest_framework_simplejwt.tokens import RefreshToken

    client = APIClient()
    token = RefreshToken.for_user(user)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token.access_token}")
    client.refresh_token = str(token)
    return client
