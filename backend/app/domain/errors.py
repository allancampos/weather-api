"""Things that can go wrong in the application's own terms.

Nothing here knows about HTTP. app/api/errors.py decides which status each error becomes.
"""


class DomainError(Exception):
    """Base class for expected failures that a client should be told about."""


class DatabaseUnavailable(DomainError):
    """PostgreSQL cannot be reached."""


class CityNotFound(DomainError):
    """No place matches what the client asked for. The message is shown to the client."""

    def __init__(self, wanted: str) -> None:
        super().__init__(f"No place matches '{wanted}'.")


class ProviderTimeout(DomainError):
    """The weather provider took too long."""


class ProviderUnavailable(DomainError):
    """The weather provider cannot be reached, or failed."""


class ProviderBadResponse(DomainError):
    """The weather provider answered with something we do not understand."""


class ProviderQuotaExceeded(DomainError):
    """We have used up the calls that the weather provider allows."""


class ProviderMisconfigured(DomainError):
    """The weather provider refuses our API key."""
