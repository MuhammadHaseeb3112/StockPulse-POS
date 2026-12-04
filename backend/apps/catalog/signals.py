from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.tenants.models import Store

from .seed import seed_store_catalog


@receiver(post_save, sender=Store, dispatch_uid="catalog_seed_new_store")
def seed_new_store(sender, instance, created, raw=False, **kwargs):
    if created and not raw:
        seed_store_catalog(instance)
