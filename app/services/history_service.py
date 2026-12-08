"""In-memory session-scoped analysis history store."""

from collections import OrderedDict
from threading import Lock
from typing import Optional

from app.schemas import HistoryEntry


class SessionHistoryStore:
    """Thread-safe in-memory store for session JD analyses."""

    def __init__(self, max_items_per_session: int = 20, max_sessions: int = 500):
        self._max_items = max(1, max_items_per_session)
        self._max_sessions = max(10, max_sessions)
        self._lock = Lock()
        self._sessions: OrderedDict[str, list[HistoryEntry]] = OrderedDict()

    def add_entry(self, session_id: str, entry: HistoryEntry) -> None:
        """Prepend an analysis entry to the session history."""
        with self._lock:
            if session_id in self._sessions:
                self._sessions.move_to_end(session_id)
                entries = self._sessions[session_id]
            else:
                if len(self._sessions) >= self._max_sessions:
                    self._sessions.popitem(last=False)
                entries = []
                self._sessions[session_id] = entries

            entries.insert(0, entry)
            if len(entries) > self._max_items:
                del entries[self._max_items :]

    def list_entries(self, session_id: str) -> list[HistoryEntry]:
        """Return all saved entries for a session (newest first)."""
        with self._lock:
            if session_id not in self._sessions:
                return []
            self._sessions.move_to_end(session_id)
            return list(self._sessions[session_id])

    def get_entry(self, session_id: str, analysis_id: str) -> Optional[HistoryEntry]:
        """Fetch a single entry by ID within the given session."""
        with self._lock:
            entries = self._sessions.get(session_id, [])
            for item in entries:
                if item.analysis_id == analysis_id:
                    return item
            return None

    def clear_session(self, session_id: str) -> int:
        """Delete all history entries for a session and return removed count."""
        with self._lock:
            entries = self._sessions.pop(session_id, [])
            return len(entries)
