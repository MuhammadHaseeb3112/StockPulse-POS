"""
Fill an existing store with demo data.

    python manage.py seed_demo --owner testuser            # add demo data to testuser's store
    python manage.py seed_demo --owner testuser --reset    # remove old demo data, then add it again
    python manage.py seed_demo --owner testuser --reset --remove-only   # only remove demo data

--reset removes only rows that seed_demo made (listed in DemoRecord). The store's own products,
customers, bills, the owner and the store settings are never changed.
"""

from django.core.management.base import BaseCommand, CommandError

from apps.tenants.demo import DEMO_PASSWORD, DemoError, find_owner, remove_demo, seed_demo


class Command(BaseCommand):
    help = "Add demo products, stock, customers and bills to an existing store."

    def add_arguments(self, parser):
        parser.add_argument("--owner", required=True, help="Username of the store owner.")
        parser.add_argument(
            "--reset", action="store_true", help="Remove demo data made earlier by seed_demo first."
        )
        parser.add_argument(
            "--remove-only", action="store_true", help="With --reset: remove demo data and add nothing."
        )

    def handle(self, *args, **options):
        if options["remove_only"] and not options["reset"]:
            raise CommandError("--remove-only works only together with --reset.")
        try:
            owner = find_owner(options["owner"])
            self.stdout.write(f"Store: {owner.store.name} (owner: {owner.username})")
            if options["reset"]:
                self._remove(owner.store)
            if options["remove_only"]:
                return
            result = seed_demo(owner)
        except DemoError as exc:
            raise CommandError(str(exc)) from exc
        self._report(result)

    def _remove(self, store):
        result = remove_demo(store)
        if not result.deleted and result.kept_branch is None:
            self.stdout.write("No demo data to remove.")
            return
        total = sum(result.deleted.values())
        self.stdout.write(self.style.SUCCESS(f"Removed old demo data ({total} rows)."))
        if result.kept_branch is not None:
            self.stdout.write(
                self.style.WARNING(
                    f"Kept branch {result.kept_branch} because your own data uses it: "
                    + ", ".join(result.kept_branch_reasons)
                )
            )

    def _report(self, r):
        c = r.counts
        ok = self.style.SUCCESS
        self.stdout.write(ok("Demo data added."))
        self.stdout.write(f"  Main branch:   {r.main_branch}")
        if r.second_branch is None:
            self.stdout.write("  Second branch: none (other branches are turned off)")
        else:
            note = " - new" if r.branch_created else " - existing"
            self.stdout.write(f"  Second branch: {r.second_branch}{note}")
        self.stdout.write(
            f"  Products: {c['catalog.product']} ({c['catalog.productvariant']} sizes/colors), "
            f"customers: {c['customers.customer']}, bills: {c['sales']} "
            f"({c['voided']} voided), returns: {c['returns']}, udhaar payments: {c['payments']}"
        )
        self.stdout.write("")
        self.stdout.write(ok("Demo logins (password for both: " + DEMO_PASSWORD + ")"))
        self.stdout.write(f"  Manager: {r.manager.username}")
        self.stdout.write(f"  Cashier: {r.cashier.username}")
