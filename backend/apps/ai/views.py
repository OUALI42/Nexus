from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.documents.selectors import courses_in, get_course
from apps.subjects.selectors import get_locker

from .exceptions import CourseNotReady
from .llm import is_external_provider
from .models import AIJob
from .quotas import daily_limit, generations_today, reserve_generation
from .serializers import (
    AIJobSerializer,
    QuizGenerationRequestSerializer,
    QuotaSerializer,
)
from .services import ensure_course_ready
from .tasks import generate_quiz_task, generate_sheet_task


class CourseSheetGenerationView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={202: AIJobSerializer})
    def post(self, request, pk):
        course = get_course(request.user, pk)  # 404 for someone else's course
        ensure_course_ready(course)  # 409 with a readable reason
        job = reserve_generation(
            request.user,
            AIJob.Kind.SHEET_GENERATION,
            job_input={"document_id": course.pk},
        )  # 429
        # After COMMIT: the worker must find the job in the database.
        transaction.on_commit(lambda: generate_sheet_task.delay(job.pk))
        return Response(AIJobSerializer(job).data, status=status.HTTP_202_ACCEPTED)


class LockerQuizGenerationView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=QuizGenerationRequestSerializer, responses={202: AIJobSerializer}
    )
    def post(self, request, locker_pk):
        locker = get_locker(request.user, locker_pk)  # 404 for someone else's locker
        serializer = QuizGenerationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ids = serializer.validated_data["course_ids"]
        question_count = serializer.validated_data["question_count"]

        courses = list(courses_in(locker).filter(pk__in=ids))
        if len(courses) != len(ids):
            # Same answer whether the course is elsewhere or does not exist.
            raise ValidationError({"course_ids": ["Choisis des cours de ce casier."]})
        for course in courses:
            try:
                ensure_course_ready(course)
            except CourseNotReady as error:
                raise CourseNotReady(f"« {course.title} » : {error.detail}") from error

        job = reserve_generation(
            request.user,
            AIJob.Kind.QUIZ_GENERATION,
            job_input={
                "locker_id": locker.pk,
                "document_ids": ids,
                "question_count": question_count,
            },
        )  # 429
        transaction.on_commit(lambda: generate_quiz_task.delay(job.pk))
        return Response(AIJobSerializer(job).data, status=status.HTTP_202_ACCEPTED)


class AIJobDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=AIJobSerializer)
    def get(self, request, public_id):
        job = get_object_or_404(AIJob, public_id=public_id, user=request.user)
        return Response(AIJobSerializer(job).data)


QUOTA_KINDS = {
    "sheet": AIJob.Kind.SHEET_GENERATION,
    "quiz": AIJob.Kind.QUIZ_GENERATION,
}


class GenerationQuotaView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        parameters=[OpenApiParameter("kind", str, enum=list(QUOTA_KINDS))],
        responses=QuotaSerializer,
    )
    def get(self, request):
        kind = QUOTA_KINDS.get(request.query_params.get("kind", "sheet"))
        if kind is None:
            raise ValidationError({"kind": ["Valeur inconnue."]})
        limit = daily_limit(request.user, kind)
        used = generations_today(request.user, kind)
        data = {
            "limit": limit,
            "used": used,
            "remaining": max(limit - used, 0),
            "external_processing": is_external_provider(),
        }
        if kind == AIJob.Kind.QUIZ_GENERATION:
            data["min_questions"] = settings.QUIZ_MIN_QUESTIONS
            data["max_questions"] = settings.QUIZ_MAX_QUESTIONS
            data["max_courses"] = settings.QUIZ_MAX_COURSES

        return Response(QuotaSerializer(data).data)
