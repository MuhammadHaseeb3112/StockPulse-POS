from django.urls import path
from rest_framework.routers import SimpleRouter

from .views import (
    BrandViewSet,
    CategoryViewSet,
    ColorViewSet,
    LabelsView,
    ProductViewSet,
    SizeSetViewSet,
    UnitViewSet,
    VariantViewSet,
)

router = SimpleRouter()
router.register("units", UnitViewSet, basename="unit")
router.register("size-sets", SizeSetViewSet, basename="size-set")
router.register("colors", ColorViewSet, basename="color")
router.register("categories", CategoryViewSet, basename="category")
router.register("brands", BrandViewSet, basename="brand")
router.register("products", ProductViewSet, basename="product")
router.register("variants", VariantViewSet, basename="variant")

urlpatterns = [path("labels/", LabelsView.as_view(), name="labels"), *router.urls]
