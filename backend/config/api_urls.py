from django.urls import include, path

from apps.core.views import health

# Each domain app will add its own urls.py here, story by story.
urlpatterns = [
    path("health/", health, name="health"),
    path("auth/", include("apps.accounts.urls")),
    path("lockers/", include("apps.subjects.urls")),
    path("courses/", include("apps.documents.urls")),
    path("sheets/", include("apps.revision.urls")),
    path("ai/", include("apps.ai.urls")),
    path("", include("apps.quizzes.urls")),
]
