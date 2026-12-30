from django.conf import settings
from rest_framework import serializers

from .models import AIJob


class AIJobSerializer(serializers.ModelSerializer):
    # The UUID, never the sequential id (which reveals platform activity).
    id = serializers.UUIDField(source="public_id", read_only=True)
    sheet_id = serializers.SerializerMethodField()
    quiz_id = serializers.SerializerMethodField()

    class Meta:
        model = AIJob
        fields = [
            "id",
            "kind",
            "status",
            "error",
            "sheet_id",
            "quiz_id",
            "created_at",
            "finished_at",
        ]
        read_only_fields = fields

    def get_sheet_id(self, job: AIJob) -> int | None:
        return job.result.get("sheet_id")

    def get_quiz_id(self, job: AIJob) -> int | None:
        return job.result.get("quiz_id")


class QuotaSerializer(serializers.Serializer):
    limit = serializers.IntegerField()
    used = serializers.IntegerField()
    remaining = serializers.IntegerField()
    external_processing = serializers.BooleanField()
    # Quizzes only: the form is built from the server's limits.
    min_questions = serializers.IntegerField(required=False)
    max_questions = serializers.IntegerField(required=False)
    max_courses = serializers.IntegerField(required=False)


class QuizGenerationRequestSerializer(serializers.Serializer):
    course_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1), allow_empty=False
    )
    question_count = serializers.IntegerField()

    # Limits read at request time: they come from settings (and from tests).
    def validate_course_ids(self, value):
        if len(value) > settings.QUIZ_MAX_COURSES:
            raise serializers.ValidationError(
                f"Choisis au plus {settings.QUIZ_MAX_COURSES} cours."
            )
        if len(set(value)) != len(value):
            raise serializers.ValidationError(
                "Chaque cours ne peut être choisi qu'une fois."
            )
        return value

    def validate_question_count(self, value):
        low, high = settings.QUIZ_MIN_QUESTIONS, settings.QUIZ_MAX_QUESTIONS
        if not low <= value <= high:
            raise serializers.ValidationError(
                f"Choisis entre {low} et {high} questions."
            )
        return value
