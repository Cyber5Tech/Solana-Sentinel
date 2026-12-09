class WatchlistError(Exception):
    code = "watchlist_error"
    status_code = 500

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class WatchlistValidationError(WatchlistError):
    code = "watchlist_validation_error"
    status_code = 422


class WatchlistNotFound(WatchlistError):
    code = "watchlist_not_found"
    status_code = 404


class WatchlistTargetNotFound(WatchlistError):
    code = "watchlist_target_not_found"
    status_code = 404


class DuplicateWatchlistEntry(WatchlistError):
    code = "duplicate_watchlist_entry"
    status_code = 409


class WatchlistScanInProgress(WatchlistError):
    code = "watchlist_scan_in_progress"
    status_code = 409


class WatchlistStorageFailure(WatchlistError):
    code = "watchlist_storage_error"
    status_code = 500
