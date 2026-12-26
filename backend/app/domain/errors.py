"""Things that can go wrong in the application's own terms.

Nothing here knows about HTTP. app/api/errors.py decides which status each error becomes.
"""


class DomainError(Exception):
    """Base class for expected failures that a client should be told about."""


class DatabaseUnavailable(DomainError):
    """PostgreSQL cannot be reached."""
