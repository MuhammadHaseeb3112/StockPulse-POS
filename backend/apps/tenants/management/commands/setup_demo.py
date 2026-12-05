"""
Create (or refresh) the public demo store in one step, for the demo server.

    python manage.py setup_demo                       # store "Kapra Bazaar (Demo)", owner "demo"
    python manage.py setup_demo --username demo --store "Kapra Bazaar (Demo)" --type both   # clothing or both

- Creates the store, its Main branch and the owner when the owner does not exist yet.
- Sets the shared demo password for the owner (no "change password" step).
- Adds demo products, stock, customers, bills and staff (manager + cashier) once.
Run it again at any time: it never adds the demo data twice. The nightly reset on the demo
server empties the whole demo database first (manage.py flush), then runs this command.
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts.models import User
from apps.core.exceptions import BusinessError
from apps.core.roles import Role
from apps.tenants.demo import DEMO_PASSWORD, DemoError, has_demo, seed_demo
from apps.tenants.models import StoreType
from apps.tenants.services import create_store_with_owner


class Command(BaseCommand):
    help = "Create the public demo store, owner and demo data (safe to run again)."

    def add_arguments(self, parser):
        parser.add_argument("--username", default="demo", help="Owner username (default: demo).")
        parser.add_argument("--store", default="Kapra Bazaar (Demo)", help="Store name for a new store.")
        parser.add_argument(
            "--type", default=StoreType.CLOTHING, choices=StoreType.values, help="Store type."
        )

    def handle(self, *args, **options):
        username = options["username"].strip()
        try:
            with transaction.atomic():
                owner = User.objects.select_related("store").filter(username__iexact=username).first()
                if owner is None:
                    _, _, owner, _ = create_store_with_owner(
                        store_name=options["store"],
                        owner_username=username,
                        owner_first_name="Demo",
                        owner_last_name="Owner",
                        store_type=options["type"],
                    )
                    self.stdout.write(f"Created store: {owner.store.name}")
                elif owner.role != Role.OWNER or owner.store_id is None:
                    raise CommandError(f'User "{owner.username}" exists and is not a store owner.')
                owner.set_password(DEMO_PASSWORD)
                owner.must_change_password = False
                owner.is_active = True
                owner.save(update_fields=["password", "must_change_password", "is_active"])
                if has_demo(owner.store):
                    self.stdout.write("Demo data is already there.")
                else:
                    seed_demo(owner)
                    self.stdout.write(self.style.SUCCESS("Demo data added."))
        except (DemoError, BusinessError) as exc:
            raise CommandError(str(exc)) from exc

        logins = [owner.username] + list(
            User.objects.filter(store=owner.store, is_active=True)
            .exclude(pk=owner.pk)
            .order_by("role", "username")
            .values_list("username", flat=True)
        )
        self.stdout.write(self.style.SUCCESS(f"Demo logins (password {DEMO_PASSWORD}): " + ", ".join(logins)))
