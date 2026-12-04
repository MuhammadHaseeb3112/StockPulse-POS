"""Base models used by every StockPulse app."""

from django.db import models


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class TenantQuerySet(models.QuerySet):
    def for_store(self, store):
        """Rows of one store only. Accepts a Store or a store id."""
        store_id = getattr(store, "pk", store)
        return self.filter(store_id=store_id)


class TenantModel(TimeStampedModel):
    """
    Every business table inherits this. Golden rule 1: every query filters by store.

    Use `Model.objects.for_store(request.user.store_id)` or `StoreScopedMixin` in views.
    """

    store = models.ForeignKey(
        "tenants.Store",
        on_delete=models.PROTECT,
        related_name="+",
        db_index=True,
    )

    objects = TenantQuerySet.as_manager()

    class Meta:
        abstract = True
