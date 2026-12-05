from django.urls import path

from .views import (
    AdjustmentsReportView,
    DailyReportView,
    DashboardView,
    ProfitReportView,
    UdhaarReportView,
    VoidedReportView,
)

urlpatterns = [
    path("dashboard/", DashboardView.as_view(), name="report-dashboard"),
    path("daily/", DailyReportView.as_view(), name="report-daily"),
    path("udhaar/", UdhaarReportView.as_view(), name="report-udhaar"),
    path("profit/", ProfitReportView.as_view(), name="report-profit"),
    path("voided/", VoidedReportView.as_view(), name="report-voided"),
    path("adjustments/", AdjustmentsReportView.as_view(), name="report-adjustments"),
]
