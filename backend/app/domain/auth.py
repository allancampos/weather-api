from dataclasses import dataclass
from datetime import timedelta


@dataclass(frozen=True, slots=True)
class Tokens:
    """What a client holds while it is logged in."""

    access_token: str
    access_lifetime: timedelta
    refresh_token: str
    refresh_lifetime: timedelta
