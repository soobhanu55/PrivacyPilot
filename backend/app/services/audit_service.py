from __future__ import annotations

from collections import deque

from app.models.schemas import AuditLogEntry


class AuditService:
    def __init__(self) -> None:
        self._entries: deque[AuditLogEntry] = deque(maxlen=10000)

    def log(self, entry: AuditLogEntry) -> None:
        self._entries.appendleft(entry)

    def entries_for(self, workflow_id: str) -> list[AuditLogEntry]:
        """One analysis only: this log is shared by all tenants, so it must never be handed out whole."""
        return [e for e in self._entries if e.workflow_id == workflow_id]


audit_service = AuditService()
