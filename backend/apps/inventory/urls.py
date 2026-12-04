from django.urls import path
from rest_framework.routers import SimpleRouter

from .views import AdjustView, MovementViewSet, ReceiveView, StockView, TransferView

router = SimpleRouter()
router.register("movements", MovementViewSet, basename="movement")

urlpatterns = [
    path("stock/", StockView.as_view(), name="stock"),
    path("stock/receive/", ReceiveView.as_view(), name="stock-receive"),
    path("stock/adjust/", AdjustView.as_view(), name="stock-adjust"),
    path("stock/transfer/", TransferView.as_view(), name="stock-transfer"),
    *router.urls,
]
