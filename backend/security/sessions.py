import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from threading import Lock


@dataclass(frozen=True)
class SessionRecord:
    expires_at: datetime


class SessionStore:
    """Bounded in-memory operator sessions with explicit revocation."""

    def __init__(
        self,
        *,
        ttl_seconds: int,
        max_sessions: int = 8,
    ) -> None:
        self.ttl_seconds = ttl_seconds
        self.max_sessions = max_sessions
        self._sessions: dict[str, SessionRecord] = {}
        self._lock = Lock()

    def create(self) -> tuple[str, SessionRecord]:
        now = datetime.now(timezone.utc)
        session_id = secrets.token_urlsafe(32)
        record = SessionRecord(expires_at=now + timedelta(seconds=self.ttl_seconds))
        key = self._key(session_id)
        with self._lock:
            self._purge_expired(now)
            self._sessions[key] = record
            while len(self._sessions) > self.max_sessions:
                oldest_key = next(iter(self._sessions))
                self._sessions.pop(oldest_key, None)
        return session_id, record

    def validate(self, session_id: str | None) -> SessionRecord | None:
        if not session_id:
            return None
        now = datetime.now(timezone.utc)
        key = self._key(session_id)
        with self._lock:
            record = self._sessions.get(key)
            if record is None:
                return None
            if record.expires_at <= now:
                self._sessions.pop(key, None)
                return None
            return record

    def revoke(self, session_id: str | None) -> bool:
        if not session_id:
            return False
        with self._lock:
            return self._sessions.pop(self._key(session_id), None) is not None

    def revoke_all(self) -> None:
        with self._lock:
            self._sessions.clear()

    def active_count(self) -> int:
        with self._lock:
            self._purge_expired(datetime.now(timezone.utc))
            return len(self._sessions)

    def _purge_expired(self, now: datetime) -> None:
        expired = [
            key
            for key, record in self._sessions.items()
            if record.expires_at <= now
        ]
        for key in expired:
            self._sessions.pop(key, None)

    @staticmethod
    def _key(session_id: str) -> str:
        return hashlib.sha256(session_id.encode("utf-8")).hexdigest()
