from django.db import migrations


def seed_existing(apps, schema_editor):
    """Stores created before Phase 1A part 2 get the default units and size sets too."""
    from apps.catalog.seed import seed_store_catalog

    Store = apps.get_model("tenants", "Store")
    Unit = apps.get_model("catalog", "Unit")
    SizeSet = apps.get_model("catalog", "SizeSet")
    for store in Store.objects.all():
        seed_store_catalog(store, unit_model=Unit, size_set_model=SizeSet)


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0001_initial"),
        ("tenants", "0003_document_counter"),
    ]

    operations = [migrations.RunPython(seed_existing, migrations.RunPython.noop)]
