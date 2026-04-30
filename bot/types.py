from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(slots=True)
class Note:
    id: int
    text: str
    created_at: float

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(slots=True)
class Reminder:
    id: int
    chat_id: int
    text: str
    due_at: float
    created_at: float
    sent: bool = False
    kind: str = "reminder"

    def to_dict(self) -> dict:
        return asdict(self)
