from .base import *

# Fast hashing: Argon2 is deliberately slow, irrelevant in tests.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

DATABASES["default"]["TEST"] = {
    "CHARSET": "utf8mb4",
    "COLLATION": "utf8mb4_0900_ai_ci",
}

CACHES = {
    "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"},
}

# Tasks run synchronously in tests: no worker or Redis needed.
CELERY_TASK_ALWAYS_EAGER = True
# An exception inside a task fails the test instead of being swallowed.
CELERY_TASK_EAGER_PROPAGATES = True

# Tests never call a real provider.
LLM_PROVIDER = "fake"
MISTRAL_API_KEY = ""
