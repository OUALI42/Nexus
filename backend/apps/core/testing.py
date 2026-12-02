"""Shared test constants. Lives outside conftest.py so tests can import it."""

# Django accepts an unmasked 32-char secret both in the cookie and the header.
CSRF_SECRET = "a" * 32
