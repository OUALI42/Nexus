from decimal import ROUND_HALF_UP, Decimal

from django.urls import reverse
from rest_framework import serializers

from .models import Choice, Question, Quiz, QuizAttempt

# --- While playing: no field can carry the right answer ---------------------


class PlayChoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Choice
        fields = ["id", "label"]  # never is_correct


class PlayQuestionSerializer(serializers.ModelSerializer):
    choices = PlayChoiceSerializer(many=True, read_only=True)

    class Meta:
        model = Question
        fields = ["id", "position", "statement", "choices"]  # never explanation


class QuizPlaySerializer(serializers.ModelSerializer):
    locker_id = serializers.IntegerField(source="subject_id", read_only=True)
    questions = PlayQuestionSerializer(many=True, read_only=True)

    class Meta:
        model = Quiz
        fields = ["id", "locker_id", "title", "questions"]


class QuizSummarySerializer(serializers.ModelSerializer):
    question_count = serializers.IntegerField(read_only=True)
    in_progress = serializers.BooleanField(read_only=True)
    last_attempt = serializers.SerializerMethodField()

    class Meta:
        model = Quiz
        fields = [
            "id",
            "title",
            "question_count",
            "in_progress",
            "last_attempt",
            "created_at",
        ]

    def get_last_attempt(self, quiz) -> dict | None:
        if quiz.last_attempt_id is None:
            return None
        return {
            "id": quiz.last_attempt_id,
            "score": float(quiz.last_score),
            "max_score": quiz.last_max_score,
        }


class AttemptStateSerializer(serializers.ModelSerializer):
    quiz_id = serializers.IntegerField(read_only=True)
    question_count = serializers.IntegerField(source="max_score", read_only=True)
    answers = serializers.SerializerMethodField()

    class Meta:
        model = QuizAttempt
        fields = [
            "id",
            "quiz_id",
            "question_count",
            "answers",
            "started_at",
            "finished_at",
        ]

    def get_answers(self, attempt) -> dict[str, int]:
        # {question id: chosen choice id}: lets the front resume where the student left.
        return {
            str(answer.question_id): answer.selected_choice_id
            for answer in attempt.answers.all()
            if answer.selected_choice_id is not None
        }


class AnswerSerializer(serializers.Serializer):
    choice_id = serializers.IntegerField(min_value=1)


# --- After submitting: corrections ------------------------------------------


class AttemptResultSerializer(serializers.ModelSerializer):
    quiz_id = serializers.IntegerField(read_only=True)
    quiz_title = serializers.CharField(source="quiz.title", read_only=True)
    locker_id = serializers.IntegerField(source="quiz.subject_id", read_only=True)
    score = serializers.DecimalField(
        max_digits=6, decimal_places=2, coerce_to_string=False, read_only=True
    )
    percentage = serializers.SerializerMethodField()
    questions = serializers.SerializerMethodField()

    class Meta:
        model = QuizAttempt
        fields = [
            "id",
            "quiz_id",
            "quiz_title",
            "locker_id",
            "score",
            "max_score",
            "percentage",
            "questions",
            "started_at",
            "finished_at",
        ]

    def get_percentage(self, attempt) -> int:
        if not attempt.max_score:
            return 0
        # Half up, like Math.round on the front: 5/8 shows 63 % everywhere.
        # (Python's round() would give 62: it rounds half to even.)
        value = Decimal(attempt.score) * 100 / attempt.max_score
        return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))

    def get_questions(self, attempt) -> list[dict]:
        selected = {
            answer.question_id: answer.selected_choice_id
            for answer in attempt.answers.all()
        }
        questions = attempt.quiz.questions.select_related(
            "source_document"
        ).prefetch_related("choices")
        items = []
        for question in questions:
            choices = list(question.choices.all())
            correct_id = next((c.pk for c in choices if c.is_correct), None)
            chosen_id = selected.get(question.pk)
            items.append(
                {
                    "id": question.pk,
                    "position": question.position,
                    "statement": question.statement,
                    "choices": [{"id": c.pk, "label": c.label} for c in choices],
                    "selected_choice_id": chosen_id,
                    "correct_choice_id": correct_id,
                    "is_correct": chosen_id is not None and chosen_id == correct_id,
                    "explanation": question.explanation,
                    "source": self._source(question, attempt),
                }
            )
        return items

    def _source(self, question, attempt) -> dict | None:
        course = question.source_document
        # Deleted course (SET_NULL), or, defensively, a course of someone else.
        if course is None or course.owner_id != attempt.user_id:
            return None
        url = reverse("courses:file", args=[course.pk])
        if question.source_page:
            url += f"#page={question.source_page}"
        return {
            "course_id": course.pk,
            "course_title": course.title,
            "page": question.source_page,
            "url": url,
        }
