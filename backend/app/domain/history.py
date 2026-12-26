from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class HistoryPosition:
    """The place of one entry in the history. The next page starts after it."""

    searched_at: datetime
    # Two entries can have the same time. The ID decides which of them comes first.
    id: UUID
