from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.documents.selectors import get_course

from .llm import is_external_provider
from .models import AIJob
from .quotas import daily_sheet_limit, reserve_sheet_generation, sheet_generations_today
from .serializers import AIJobSerializer, QuotaSerializer
from .services import ensure_course_ready
from .tasks import generate_sheet_task


class CourseSheetGenerationView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={202: AIJobSerializer})
    def post(self, request, pk):
        course = get_course(request.user, pk)  # 404 for someone else's course
        ensure_course_ready(course)  # 409 with a readable reason
        job = reserve_sheet_generation(request.user, document_id=course.pk)  # 429
        # After COMMIT: the worker must find the job in the database.
        transaction.on_commit(lambda: generate_sheet_task.delay(job.pk))
        return Response(AIJobSerializer(job).data, status=status.HTTP_202_ACCEPTED)


class AIJobDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=AIJobSerializer)
    def get(self, request, public_id):
        job = get_object_or_404(AIJob, public_id=public_id, user=request.user)
        return Response(AIJobSerializer(job).data)


class SheetQuotaView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=QuotaSerializer)
    def get(self, request):
        limit = daily_sheet_limit(request.user)
        used = sheet_generations_today(request.user)
        data = {
            "limit": limit,
            "used": used,
            "remaining": max(limit - used, 0),
            "external_processing": is_external_provider(),
        }
        return Response(QuotaSerializer(data).data)
