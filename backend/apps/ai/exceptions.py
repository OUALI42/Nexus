from rest_framework import status
from rest_framework.exceptions import APIException


class QuotaExceeded(APIException):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    default_code = "ai_quota_exceeded"
    default_detail = "Tu as atteint ta limite de fiches générées pour aujourd'hui."

    def __init__(self, limit: int, what: str = "fiches générées"):
        super().__init__(
            f"Tu as atteint ta limite de {limit} {what} par jour. "
            "Elle se réinitialise à minuit."
        )


class CourseNotReady(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "course_not_ready"
    default_detail = "Ce cours ne peut pas encore servir à générer une fiche."
