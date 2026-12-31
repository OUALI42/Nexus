from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.subjects.selectors import get_locker

from .selectors import get_attempt, get_quiz, quizzes_in
from .serializers import (
    AnswerSerializer,
    AttemptResultSerializer,
    AttemptStateSerializer,
    QuizPlaySerializer,
    QuizSummarySerializer,
)
from .services import save_answer, start_or_resume_attempt, submit_attempt


def _attempt_payload(attempt):
    # Corrections only once the attempt is finished: never before (S10 criterion).
    if attempt.finished_at is None:
        return AttemptStateSerializer(attempt).data
    return AttemptResultSerializer(attempt).data


class LockerQuizzesView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=QuizSummarySerializer(many=True))
    def get(self, request, locker_pk):
        locker = get_locker(request.user, locker_pk)
        return Response(QuizSummarySerializer(quizzes_in(locker), many=True).data)


class QuizDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=QuizPlaySerializer)
    def get(self, request, pk):
        return Response(QuizPlaySerializer(get_quiz(request.user, pk)).data)


class QuizAttemptsView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=None,
        responses={200: AttemptStateSerializer, 201: AttemptStateSerializer},
    )
    def post(self, request, pk):
        quiz = get_quiz(request.user, pk)
        attempt, created = start_or_resume_attempt(request.user, quiz)
        code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
        return Response(AttemptStateSerializer(attempt).data, status=code)


class AttemptDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=AttemptResultSerializer)
    def get(self, request, pk):
        return Response(_attempt_payload(get_attempt(request.user, pk)))


class AttemptAnswerView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=AnswerSerializer, responses=AttemptStateSerializer)
    def put(self, request, pk, question_pk):
        attempt = get_attempt(request.user, pk)
        serializer = AnswerSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        save_answer(
            attempt,
            question_id=question_pk,
            choice_id=serializer.validated_data["choice_id"],
        )
        # The up-to-date state: the front never has to guess what was saved.
        return Response(AttemptStateSerializer(attempt).data)


class AttemptSubmitView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses=AttemptResultSerializer)
    def post(self, request, pk):
        attempt = submit_attempt(get_attempt(request.user, pk))
        return Response(AttemptResultSerializer(attempt).data)
