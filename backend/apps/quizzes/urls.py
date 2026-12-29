from django.urls import path

from .views import (
    AttemptAnswerView,
    AttemptDetailView,
    AttemptSubmitView,
    QuizAttemptsView,
    QuizDetailView,
)

app_name = "quizzes"

urlpatterns = [
    path("quizzes/<int:pk>/", QuizDetailView.as_view(), name="detail"),
    path("quizzes/<int:pk>/attempts/", QuizAttemptsView.as_view(), name="attempts"),
    path("attempts/<int:pk>/", AttemptDetailView.as_view(), name="attempt"),
    path(
        "attempts/<int:pk>/answers/<int:question_pk>/",
        AttemptAnswerView.as_view(),
        name="answer",
    ),
    path("attempts/<int:pk>/submit/", AttemptSubmitView.as_view(), name="submit"),
]
