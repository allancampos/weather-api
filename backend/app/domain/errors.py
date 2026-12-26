"""Things that can go wrong in the application's own terms.

Nothing here knows about HTTP. app/api/errors.py decides which status each error becomes.
"""

from math import ceil


class DomainError(Exception):
    """Base class for expected failures that a client should be told about."""

    # Set when waiting this long is likely to help.
    retry_after_seconds: int | None = None


class DatabaseUnavailable(DomainError):
    """PostgreSQL cannot be reached."""


class CityNotFound(DomainError):
    """No place matches what the client asked for. The message is shown to the client."""

    def __init__(self, wanted: str) -> None:
        super().__init__(f"No place matches '{wanted}'.")


class RateLimited(DomainError):
    """One client asks for too much."""

    def __init__(self, wait_seconds: float) -> None:
        super().__init__()
        self.retry_after_seconds = ceil(wait_seconds)


class EmailTaken(DomainError):
    """An account with this email address exists already."""


class InvalidCredentials(DomainError):
    """The email is unknown or the password is wrong. Clients are not told which."""


class InvalidRefreshToken(DomainError):
    """The session has ended: its token is unknown, expired, revoked or used before."""


class NotAuthenticated(DomainError):
    """A valid access token is needed."""


class CrossOriginRequest(DomainError):
    """A page on another website sent this request."""


class AlreadyFavourite(DomainError):
    """The user has saved this place before."""


class FavouriteLimitReached(DomainError):
    """The user has as many favourites as we allow."""


class FavouriteNotFound(DomainError):
    """The user has no favourite with this ID. It may belong to someone else."""


class ProviderError(DomainError):
    """The weather provider gave us no weather. Older weather can be used instead."""


class ProviderTimeout(ProviderError):
    """The weather provider took too long."""


class ProviderUnavailable(ProviderError):
    """The weather provider cannot be reached, or failed."""


class ProviderBadResponse(ProviderError):
    """The weather provider answered with something we do not understand."""


class ProviderQuotaExceeded(ProviderError):
    """We have used up the calls that the weather provider allows."""

    def __init__(self, wait_seconds: float = 60) -> None:  # OpenWeather counts per minute.
        super().__init__()
        self.retry_after_seconds = ceil(wait_seconds)


class ProviderMisconfigured(ProviderError):
    """The weather provider refuses our API key."""
