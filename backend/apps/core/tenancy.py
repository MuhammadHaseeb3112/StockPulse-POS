"""
Tenancy helpers. Golden rules 1 and 9:
- every query is filtered by the user's store;
- the working branch comes from the `X-Branch-Id` header (or the user's default branch)
  and must be one of the user's allowed branches.
"""

from rest_framework import status

from .exceptions import BusinessError
from .roles import Role

BRANCH_HEADER = "X-Branch-Id"
_CACHE_ATTR = "_stockpulse_branch"


def allowed_branches(user):
    """Branches the user may work in. Owner: every active branch of the store."""
    from apps.tenants.models import Branch

    qs = Branch.objects.for_store(user.store_id).filter(is_active=True)
    if user.role == Role.OWNER:
        return qs
    return qs.filter(user_links__user=user)


def get_branch(request):
    """
    Return the working Branch for this request, or raise BusinessError.

    Order: `X-Branch-Id` header → user's default branch → the only allowed branch.
    The result is cached on the request.
    """
    cached = getattr(request, _CACHE_ATTR, None)
    if cached is not None:
        return cached

    user = request.user
    if not getattr(user, "store_id", None):
        raise BusinessError(
            "You must belong to a store.", code="no_store", status_code=status.HTTP_403_FORBIDDEN
        )

    branches = allowed_branches(user)
    raw = request.headers.get(BRANCH_HEADER)

    if raw:
        try:
            branch_id = int(raw)
        except (TypeError, ValueError) as exc:
            raise BusinessError("Invalid branch id.", code="invalid_branch") from exc
        branch = branches.filter(pk=branch_id).first()
        if branch is None:
            # Same answer for "other store" and "not allowed" so ids of other stores do not leak.
            raise BusinessError(
                "You cannot work in this branch.",
                code="branch_not_allowed",
                status_code=status.HTTP_403_FORBIDDEN,
            )
    else:
        branch = None
        if user.default_branch_id:
            branch = branches.filter(pk=user.default_branch_id).first()
        if branch is None:
            options = list(branches[:2])
            if len(options) == 1:
                branch = options[0]
        if branch is None:
            raise BusinessError("Please choose a branch.", code="branch_required")

    setattr(request, _CACHE_ATTR, branch)
    return branch


class StoreScopedMixin:
    """
    For DRF generic views / viewsets on TenantModel tables.

    - get_queryset() returns only rows of the user's store.
    - perform_create() sets the store from the user, never from the client.
    """

    def get_queryset(self):
        qs = super().get_queryset()
        return qs.filter(store_id=self.request.user.store_id)

    def perform_create(self, serializer):
        serializer.save(store_id=self.request.user.store_id)

    @property
    def branch(self):
        return get_branch(self.request)
