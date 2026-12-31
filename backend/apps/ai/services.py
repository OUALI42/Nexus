import logging

from celery.exceptions import SoftTimeLimitExceeded
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.core.models import ContentSource
from apps.documents.models import Document
from apps.quizzes.models import Quiz
from apps.quizzes.services import InvalidQuiz, create_generated_quiz
from apps.revision.models import RevisionSheet

from .exceptions import CourseNotReady
from .llm import (
    LLMError,
    LLMInvalidOutput,
    LLMTimeout,
    complete_with_retry,
    get_llm_client,
)
from .models import AIJob
from .quiz_generation import (
    CourseInput,
    build_quiz_request,
    parse_quiz_output,
    quiz_output_tokens,
)
from .sheet_generation import build_sheet_request, parse_sheet_output, render_sheet_html

logger = logging.getLogger(__name__)

GENERIC_FAILURE = "La génération de la fiche a échoué. Réessaie plus tard."
COURSE_GONE = "Ce cours n'est plus disponible : la fiche n'a pas pu être générée."
QUIZ_GENERIC_FAILURE = "La génération du QCM a échoué. Réessaie plus tard."
QUIZ_COURSES_GONE = (
    "Un des cours choisis n'est plus disponible : le QCM n'a pas pu être généré."
)
QUIZ_INVALID = "L'IA n'a pas réussi à produire un QCM valide. Réessaie."
# Acceptance criterion: one retry when the answer does not match the schema.
QUIZ_GENERATION_ATTEMPTS = 2


def ensure_course_ready(course: Document) -> None:
    """Raises CourseNotReady with a reason the student can act on."""
    if course.status == Document.Status.FAILED:
        raise CourseNotReady(course.error_message or CourseNotReady.default_detail)
    if course.status != Document.Status.READY:
        raise CourseNotReady(
            "Ce cours est encore en cours d'analyse. Réessaie dans quelques instants."
        )
    if course.subject_id is None:
        raise CourseNotReady("Ce cours n'est rangé dans aucun casier.")


def _fail(job_id: int, message: str) -> None:
    # `message` is shown to the student: never a technical detail.
    AIJob.objects.filter(pk=job_id).update(
        status=AIJob.Status.FAILED, error=message, finished_at=timezone.now()
    )


def _succeed(job_id: int, result: dict) -> None:
    AIJob.objects.filter(pk=job_id).update(
        status=AIJob.Status.SUCCEEDED,
        error="",
        result=result,
        finished_at=timezone.now(),
    )


def run_sheet_generation(job_id: int) -> None:
    """Runs in the worker. Safe to run twice (task re-delivered after a crash)."""
    job = AIJob.objects.select_related("user").filter(pk=job_id).first()
    if job is None or job.status in (AIJob.Status.SUCCEEDED, AIJob.Status.FAILED):
        return

    # The sheet was created, but the worker died before recording the success.
    existing = RevisionSheet.objects.filter(ai_job_id=job_id).first()
    if existing is not None:
        _succeed(job_id, {**job.result, "sheet_id": existing.pk})
        return

    AIJob.objects.filter(pk=job_id).update(
        status=AIJob.Status.RUNNING, started_at=timezone.now()
    )

    # Owner filter again: the job input is never trusted on its own.
    document = (
        Document.objects.select_related("subject")
        .filter(pk=job.input.get("document_id"), owner=job.user)
        .first()
    )
    if (
        document is None
        or document.status != Document.Status.READY
        or document.subject is None
    ):
        _fail(job_id, COURSE_GONE)
        return

    pages = list(
        document.chunks.order_by("position").values_list("page_number", "content")
    )
    sheet_request = build_sheet_request(
        pages,
        max_input_tokens=settings.LLM_MAX_INPUT_TOKENS,
        max_output_tokens=settings.LLM_MAX_OUTPUT_TOKENS,
    )
    # Traceability: which prompt version produced (or failed to produce) this sheet.
    AIJob.objects.filter(pk=job_id).update(
        input={**job.input, "prompt": sheet_request.prompt_id}
    )

    try:
        response = complete_with_retry(get_llm_client(), sheet_request.request)
        # Recorded before validation: an unusable answer still cost tokens.
        AIJob.objects.filter(pk=job_id).update(
            prompt_tokens=response.prompt_tokens,
            completion_tokens=response.completion_tokens,
        )
        generated = parse_sheet_output(response.content)
    except LLMInvalidOutput as error:
        logger.warning(
            "Unusable LLM output", extra={"job_id": job_id, "error": error.detail}
        )
        _fail(job_id, error.message)
        return
    except LLMError as error:
        logger.warning(
            "LLM call failed", extra={"job_id": job_id, "error": error.detail}
        )
        _fail(job_id, error.message)
        return
    except SoftTimeLimitExceeded:
        _fail(job_id, LLMTimeout.message)
        return
    except Exception:
        logger.exception("Sheet generation failed", extra={"job_id": job_id})
        _fail(job_id, GENERIC_FAILURE)
        return

    with transaction.atomic():
        sheet = RevisionSheet.objects.create(
            owner=job.user,
            subject=document.subject,
            title=generated.title,
            # Escaped by render_sheet_html, then sanitized again by save() (S8).
            content=render_sheet_html(generated, truncated=sheet_request.truncated),
            source=ContentSource.AI,
            ai_job=job,
        )
        sheet.documents.add(document)
        _succeed(
            job_id,
            {
                "sheet_id": sheet.pk,
                "truncated": sheet_request.truncated,
                "last_page": sheet_request.last_page,
            },
        )


def _quiz_courses(job: AIJob) -> list[Document] | None:
    """The chosen courses, in the order chosen; None if one is no longer usable."""
    ids = job.input.get("document_ids") or []
    # Owner and locker filters again: the job input is never trusted on its own.
    found = {
        document.pk: document
        for document in Document.objects.filter(
            pk__in=ids,
            owner=job.user,
            subject_id=job.input.get("locker_id"),
            status=Document.Status.READY,
        )
    }
    if not ids or len(found) != len(ids):
        return None
    return [found[pk] for pk in ids]


def run_quiz_generation(job_id: int) -> None:
    """Runs in the worker. Safe to run twice (task re-delivered after a crash)."""
    job = AIJob.objects.select_related("user").filter(pk=job_id).first()
    if job is None or job.status in (AIJob.Status.SUCCEEDED, AIJob.Status.FAILED):
        return

    # The quiz was created, but the worker died before recording the success.
    existing = Quiz.objects.filter(ai_job_id=job_id).first()
    if existing is not None:
        _succeed(job_id, {**job.result, "quiz_id": existing.pk})
        return

    AIJob.objects.filter(pk=job_id).update(
        status=AIJob.Status.RUNNING, started_at=timezone.now()
    )

    documents = _quiz_courses(job)
    if documents is None:
        _fail(job_id, QUIZ_COURSES_GONE)
        return

    question_count = job.input["question_count"]
    courses = [
        CourseInput(
            document_id=document.pk,
            title=document.title,
            pages=list(
                document.chunks.order_by("position").values_list(
                    "page_number", "content"
                )
            ),
        )
        for document in documents
    ]
    quiz_request = build_quiz_request(
        courses,
        question_count=question_count,
        max_input_tokens=settings.QUIZ_MAX_INPUT_TOKENS,
        max_output_tokens=quiz_output_tokens(question_count),
    )
    AIJob.objects.filter(pk=job_id).update(
        input={**job.input, "prompt": quiz_request.prompt_id}
    )

    client = get_llm_client()
    prompt_tokens = completion_tokens = 0
    generated = None
    try:
        for attempt in range(1, QUIZ_GENERATION_ATTEMPTS + 1):
            try:
                response = complete_with_retry(client, quiz_request.request)
                # Every call is counted, even an unusable one: it cost tokens.
                prompt_tokens += response.prompt_tokens
                completion_tokens += response.completion_tokens
                AIJob.objects.filter(pk=job_id).update(
                    prompt_tokens=prompt_tokens, completion_tokens=completion_tokens
                )
                generated = parse_quiz_output(
                    response.content,
                    question_count=question_count,
                    sources=quiz_request.sources,
                )
                break
            except LLMInvalidOutput as error:
                # Raised by the client (output cut by the token limit) or by the
                # schema validation: in both cases, one more try.
                # error.detail holds field names and counts only, never course text.
                logger.warning(
                    "Unusable LLM output (job %s, attempt %s): %s",
                    job_id,
                    attempt,
                    error.detail,
                )
    except LLMError as error:
        logger.warning(
            "LLM call failed", extra={"job_id": job_id, "error": error.detail}
        )
        _fail(job_id, error.message)
        return
    except SoftTimeLimitExceeded:
        _fail(job_id, LLMTimeout.message)
        return
    except Exception:
        logger.exception("Quiz generation failed", extra={"job_id": job_id})
        _fail(job_id, QUIZ_GENERIC_FAILURE)
        return

    if generated is None:
        _fail(job_id, QUIZ_INVALID)
        return

    try:
        with transaction.atomic():
            quiz = create_generated_quiz(
                owner=job.user,
                locker_id=job.input["locker_id"],
                title=generated.title,
                questions=generated.questions,
                documents=documents,
                ai_job=job,
            )
            _succeed(job_id, {"quiz_id": quiz.pk, "truncated": quiz_request.truncated})
    except InvalidQuiz:
        logger.warning("Generated quiz rejected", extra={"job_id": job_id})
        _fail(job_id, QUIZ_INVALID)
