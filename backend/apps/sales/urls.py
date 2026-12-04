from rest_framework.routers import SimpleRouter

from .views import HeldSaleViewSet, SaleViewSet

router = SimpleRouter()
router.register("held", HeldSaleViewSet, basename="held-sale")
router.register("", SaleViewSet, basename="sale")

urlpatterns = router.urls
