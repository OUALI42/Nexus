from django.urls import path

from .views import AIJobDetailView, SheetQuotaView

app_name = "ai"

urlpatterns = [
    path("jobs/<uuid:public_id>/", AIJobDetailView.as_view(), name="job"),
    path("quota/", SheetQuotaView.as_view(), name="quota"),
]
