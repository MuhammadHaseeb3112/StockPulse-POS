"""Store and branch business actions."""

from django.db import transaction

from apps.accounts.models import User
from apps.accounts.services import check_username_available, generate_temporary_password
from apps.core.exceptions import BusinessError
from apps.core.roles import Role

from .models import Branch, Store, StoreType


@transaction.atomic
def create_store_with_owner(
    *,
    store_name: str,
    owner_username: str,
    owner_first_name: str = "",
    owner_last_name: str = "",
    owner_phone: str = "",
    owner_email: str = "",
    store_phone: str = "",
    store_address: str = "",
    branch_name: str = "Main",
    branch_code: str = "MAIN",
    store_type: str = StoreType.CLOTHING,
) -> tuple[Store, Branch, User, str]:
    """
    Super Admin creates a new customer: Store + first Branch + Owner with a temporary password.
    The owner must change the password on first login. Returns (store, branch, owner, password).
    """
    store_name = (store_name or "").strip()
    if not store_name:
        raise BusinessError("Store name is required.", "store_name_required")
    if store_type not in StoreType.values:
        raise BusinessError("Choose a valid store type.", "invalid_store_type")
    username = check_username_available(owner_username)

    store = Store.objects.create(
        name=store_name, phone=store_phone.strip(), address=store_address.strip(), store_type=store_type
    )
    branch = Branch.objects.create(
        store=store, name=(branch_name or "Main").strip(), code=(branch_code or "MAIN").strip()
    )
    password = generate_temporary_password()
    owner = User.objects.create_user(
        username=username,
        password=password,
        email=owner_email.strip(),
        first_name=owner_first_name.strip(),
        last_name=owner_last_name.strip(),
        phone=owner_phone.strip(),
        store=store,
        role=Role.OWNER,
        default_branch=branch,
        must_change_password=True,
    )
    return store, branch, owner, password


@transaction.atomic
def update_branch(*, branch: Branch, **fields) -> Branch:
    """Change a branch. The last active branch of a store cannot be closed."""
    if fields.get("is_active") is False and branch.is_active:
        others = Branch.objects.for_store(branch.store_id).filter(is_active=True).exclude(pk=branch.pk)
        if not others.exists():
            raise BusinessError(
                "A store needs at least one active branch.",
                "last_active_branch",
                fields={"is_active": ["This is the only active branch."]},
            )
    if "code" in fields:
        _check_branch_code(branch.store_id, fields["code"], exclude_pk=branch.pk)
    for name, value in fields.items():
        setattr(branch, name, value)
    branch.save()
    return branch


@transaction.atomic
def create_branch(*, store_id: int, name: str, code: str, phone: str = "", address: str = "") -> Branch:
    _check_branch_code(store_id, code)
    return Branch.objects.create(
        store_id=store_id, name=name.strip(), code=code, phone=phone, address=address
    )


def _check_branch_code(store_id: int, code: str, exclude_pk=None) -> None:
    code = (code or "").strip().upper()
    if not code:
        raise BusinessError(
            "Branch code is required.", "branch_code_required", fields={"code": ["Required."]}
        )
    qs = Branch.objects.for_store(store_id).filter(code=code)
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    if qs.exists():
        raise BusinessError(
            "This branch code is already used.", "branch_code_taken", fields={"code": ["Taken."]}
        )


def next_document_number(*, branch: Branch, doc_type: str) -> str:
    """
    Next number like "T-MAIN-000001". Must run inside a transaction: the counter row is locked
    so two tills never get the same number.
    """
    from .models import DOCUMENT_PREFIX, DocumentCounter

    DocumentCounter.objects.get_or_create(branch=branch, doc_type=doc_type)
    counter = DocumentCounter.objects.select_for_update().get(branch=branch, doc_type=doc_type)
    counter.last_number += 1
    counter.save(update_fields=["last_number"])
    return f"{DOCUMENT_PREFIX[doc_type]}-{branch.code}-{counter.last_number:06d}"
