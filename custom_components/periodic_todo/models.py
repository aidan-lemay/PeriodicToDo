"""Task model for Periodic ToDo."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from .schedule import normalize_schedule


def datetime_to_iso(value: datetime) -> str:
    """Serialize an aware datetime to an ISO string in UTC."""
    return value.astimezone(timezone.utc).isoformat()


def datetime_from_iso(value: Any) -> datetime:
    """Parse an ISO datetime string and require timezone awareness."""
    if not isinstance(value, str):
        raise ValueError("expected an ISO datetime string")
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("datetime must include a timezone offset")
    return parsed.astimezone(timezone.utc)


@dataclass(slots=True)
class Task:
    """A periodic task and its scheduling state."""

    id: str
    name: str
    schedule: dict[str, Any]
    enabled: bool
    created_at: datetime
    due_at: datetime
    last_completed_at: datetime | None = None
    completion_count: int = 0
    completions: list[datetime] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        """Serialize the task for storage."""
        return {
            "id": self.id,
            "name": self.name,
            "schedule": self.schedule,
            "enabled": self.enabled,
            "created_at": datetime_to_iso(self.created_at),
            "due_at": datetime_to_iso(self.due_at),
            "last_completed_at": (
                datetime_to_iso(self.last_completed_at)
                if self.last_completed_at is not None
                else None
            ),
            "completion_count": self.completion_count,
            "completions": [datetime_to_iso(item) for item in self.completions],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Task:
        """Deserialize a task from storage."""
        completions_raw = data.get("completions", [])
        if not isinstance(completions_raw, list):
            raise ValueError("completions must be a list")
        last_completed_raw = data.get("last_completed_at")
        return cls(
            id=str(data["id"]),
            name=str(data["name"]),
            schedule=normalize_schedule(data["schedule"]),
            enabled=bool(data["enabled"]),
            created_at=datetime_from_iso(data["created_at"]),
            due_at=datetime_from_iso(data["due_at"]),
            last_completed_at=(
                datetime_from_iso(last_completed_raw)
                if last_completed_raw is not None
                else None
            ),
            completion_count=int(data.get("completion_count", 0)),
            completions=[datetime_from_iso(item) for item in completions_raw],
        )
