from django.apps import AppConfig


class CatalogConfig(AppConfig):
    name = "apps.catalog"
    label = "catalog"
    verbose_name = "Products"

    def ready(self):
        from . import signals  # noqa: F401  seeds units and size sets for new stores
