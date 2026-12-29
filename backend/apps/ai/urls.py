from django.urls import path

from .views import AIJobDetailView, GenerationQuotaView

app_name = "ai"

urlpatterns = [
    path("jobs/<uuid:public_id>/", AIJobDetailView.as_view(), name="job"),
    path("quota/", GenerationQuotaView.as_view(), name="quota"),
]
