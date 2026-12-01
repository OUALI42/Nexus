from django.urls import path

from apps.ai.views import CourseSheetGenerationView

from .views import CourseFileView

app_name = "courses"

urlpatterns = [
    path("<int:pk>/file/", CourseFileView.as_view(), name="file"),
    path(
        "<int:pk>/sheet-generations/",
        CourseSheetGenerationView.as_view(),
        name="sheet_generations",
    ),
]
