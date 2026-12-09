class AlertStorageError(Exception):
    """Base error for persistent alert operations."""


class InvalidAlertTransitionError(AlertStorageError):
    """Raised when an alert lifecycle transition is not permitted."""

    def __init__(self, current_status: str, requested_status: str) -> None:
        super().__init__(
            f"Cannot transition alert from {current_status} "
            f"to {requested_status}."
        )
        self.current_status = current_status
        self.requested_status = requested_status


class InvestigationPersistenceError(AlertStorageError):
    """Raised when validated investigations cannot be stored or retrieved."""


class WatchlistNotFoundError(AlertStorageError):
    """Raised when an active watchlist does not exist."""


class WatchlistTargetNotFoundError(AlertStorageError):
    """Raised when an active watchlist target does not exist."""


class DuplicateWatchlistEntryError(AlertStorageError):
    """Raised when a watchlist name or target already exists."""


class WatchlistPersistenceError(AlertStorageError):
    """Raised when watchlist data cannot be read or written."""
