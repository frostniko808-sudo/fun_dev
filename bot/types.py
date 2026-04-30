from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(slots=True)
class Service:
    id: int
    name: str
    duration_minutes: int
    price: str
    description: str
    active: bool = True

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(slots=True)
class Slot:
    id: int
    start_at: str
    end_at: str
    note: str
    status: str = "open"
    booking_id: int | None = None

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(slots=True)
class Booking:
    id: int
    slot_id: int
    service_id: int
    service_name: str
    service_price: str
    service_duration_minutes: int
    client_chat_id: int
    client_name: str
    client_username: str
    customer_note: str
    status: str
    created_at: str
    decided_at: str | None = None
    master_comment: str = ""
    reminder_24h_sent: bool = False
    reminder_2h_sent: bool = False

    def to_dict(self) -> dict:
        return asdict(self)
