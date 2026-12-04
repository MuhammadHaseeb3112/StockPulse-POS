from django.urls import path
from rest_framework.routers import SimpleRouter

from .views import BranchViewSet, PaymentAccountViewSet, StoreView

router = SimpleRouter()
router.register("branches", BranchViewSet, basename="branch")
router.register("payment-accounts", PaymentAccountViewSet, basename="payment-account")

urlpatterns = [
    path("store/", StoreView.as_view(), name="store"),
    *router.urls,
]
