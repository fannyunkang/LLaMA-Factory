from __future__ import annotations

from typing import Dict, List


class InMemorySessionStore:
    def __init__(self) -> None:
        self.sessions: Dict[str, List[str]] = {}

    def append(self, session_id: str, message: str) -> None:
        self.sessions.setdefault(session_id, []).append(message)

    def get(self, session_id: str) -> List[str]:
        return self.sessions.get(session_id, [])

