from __future__ import annotations

from pathlib import Path
from threading import RLock
import json
from datetime import datetime, timedelta

from bot.datetime_tools import date_key, from_iso, slot_duration_minutes, to_iso
from bot.types import Booking, Service, Slot


class JsonStorage:
    def __init__(self, path: Path):
        self.path = path
        self.lock = RLock()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self._write(self._empty_state())

    def _empty_state(self) -> dict:
        return {"services": [], "slots": [], "bookings": []}

    def _read(self) -> dict:
        if not self.path.exists():
            return self._empty_state()
        with self.path.open("r", encoding="utf-8") as handle:
            return json.load(handle)

    def _write(self, payload: dict) -> None:
        with self.path.open("w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)

    def _next_id(self, items: list[dict]) -> int:
        return max((item["id"] for item in items), default=0) + 1

    def add_service(self, name: str, duration_minutes: int, price: str, description: str) -> Service:
        with self.lock:
            state = self._read()
            service = Service(
                id=self._next_id(state["services"]),
                name=name.strip(),
                duration_minutes=duration_minutes,
                price=price.strip(),
                description=description.strip(),
                active=True,
            )
            state["services"].append(service.to_dict())
            self._write(state)
            return service

    def list_services(self, active_only: bool | None = True) -> list[Service]:
        with self.lock:
            state = self._read()
            services = [Service(**item) for item in state["services"]]
            if active_only is None:
                return services
            return [service for service in services if service.active is active_only]

    def get_service(self, service_id: int) -> Service | None:
        with self.lock:
            state = self._read()
            for item in state["services"]:
                if item["id"] == service_id:
                    return Service(**item)
            return None

    def set_service_active(self, service_id: int, active: bool) -> Service:
        with self.lock:
            state = self._read()
            for item in state["services"]:
                if item["id"] == service_id:
                    item["active"] = active
                    self._write(state)
                    return Service(**item)
            raise ValueError("Услуга не найдена.")

    def _has_slot_overlap(self, slots: list[dict], start_at: datetime, end_at: datetime) -> bool:
        for item in slots:
            if item["status"] not in {"open", "held", "booked"}:
                continue
            current_start = from_iso(item["start_at"])
            current_end = from_iso(item["end_at"])
            if start_at < current_end and end_at > current_start:
                return True
        return False

    def add_slot(self, start_at: datetime, duration_minutes: int, note: str = "") -> Slot:
        end_at = start_at + timedelta(minutes=duration_minutes)
        if duration_minutes <= 0:
            raise ValueError("Длительность слота должна быть больше нуля.")

        with self.lock:
            state = self._read()
            if self._has_slot_overlap(state["slots"], start_at, end_at):
                raise ValueError("Слот пересекается с уже существующим окном или записью.")

            slot = Slot(
                id=self._next_id(state["slots"]),
                start_at=to_iso(start_at),
                end_at=to_iso(end_at),
                note=note.strip(),
                status="open",
                booking_id=None,
            )
            state["slots"].append(slot.to_dict())
            state["slots"].sort(key=lambda item: item["start_at"])
            self._write(state)
            return slot

    def add_bulk_slots(self, starts: list[datetime], duration_minutes: int, note: str = "") -> list[Slot]:
        with self.lock:
            state = self._read()
            created: list[Slot] = []
            temp_slots = list(state["slots"])
            for start_at in sorted(starts):
                end_at = start_at + timedelta(minutes=duration_minutes)
                if self._has_slot_overlap(temp_slots, start_at, end_at):
                    raise ValueError("Один из слотов пересекается с существующим окном или записью.")
                slot = Slot(
                    id=self._next_id(temp_slots),
                    start_at=to_iso(start_at),
                    end_at=to_iso(end_at),
                    note=note.strip(),
                    status="open",
                    booking_id=None,
                )
                temp_slots.append(slot.to_dict())
                created.append(slot)
            temp_slots.sort(key=lambda item: item["start_at"])
            state["slots"] = temp_slots
            self._write(state)
            return created

    def get_slot(self, slot_id: int) -> Slot | None:
        with self.lock:
            state = self._read()
            for item in state["slots"]:
                if item["id"] == slot_id:
                    return Slot(**item)
            return None

    def list_slots(self, now_dt: datetime, limit: int = 20) -> list[Slot]:
        with self.lock:
            state = self._read()
            slots = [
                Slot(**item)
                for item in state["slots"]
                if from_iso(item["start_at"]) >= now_dt
            ]
            slots.sort(key=lambda slot: slot.start_at)
            return slots[:limit]

    def list_open_slots_for_service(
        self,
        service_duration_minutes: int,
        now_dt: datetime,
        timezone_name: str,
        day_value: str | None = None,
    ) -> list[Slot]:
        with self.lock:
            state = self._read()
            slots = []
            for item in state["slots"]:
                if item["status"] != "open":
                    continue
                if from_iso(item["start_at"]) < now_dt:
                    continue
                if slot_duration_minutes(item["start_at"], item["end_at"]) < service_duration_minutes:
                    continue
                if day_value and date_key(item["start_at"], timezone_name) != day_value:
                    continue
                slots.append(Slot(**item))
            slots.sort(key=lambda slot: slot.start_at)
            return slots

    def list_available_days_for_service(
        self,
        service_duration_minutes: int,
        now_dt: datetime,
        timezone_name: str,
        limit: int = 8,
    ) -> list[str]:
        slots = self.list_open_slots_for_service(service_duration_minutes, now_dt, timezone_name)
        unique_days: list[str] = []
        seen: set[str] = set()
        for slot in slots:
            key = date_key(slot.start_at, timezone_name)
            if key in seen:
                continue
            seen.add(key)
            unique_days.append(key)
            if len(unique_days) >= limit:
                break
        return unique_days

    def create_booking(
        self,
        slot_id: int,
        service: Service,
        client_chat_id: int,
        client_name: str,
        client_username: str,
        created_at: datetime,
        customer_note: str = "",
    ) -> Booking:
        with self.lock:
            state = self._read()
            slot_item = next((item for item in state["slots"] if item["id"] == slot_id), None)
            if slot_item is None:
                raise ValueError("Слот не найден.")
            if slot_item["status"] != "open":
                raise ValueError("Это время уже занято или ожидает подтверждения.")
            if slot_duration_minutes(slot_item["start_at"], slot_item["end_at"]) < service.duration_minutes:
                raise ValueError("Выбранное окно слишком короткое для этой услуги.")

            booking = Booking(
                id=self._next_id(state["bookings"]),
                slot_id=slot_id,
                service_id=service.id,
                service_name=service.name,
                service_price=service.price,
                service_duration_minutes=service.duration_minutes,
                client_chat_id=client_chat_id,
                client_name=client_name,
                client_username=client_username,
                customer_note=customer_note.strip(),
                status="pending",
                created_at=to_iso(created_at),
            )
            state["bookings"].append(booking.to_dict())
            slot_item["status"] = "held"
            slot_item["booking_id"] = booking.id
            self._write(state)
            return booking

    def get_booking(self, booking_id: int) -> Booking | None:
        with self.lock:
            state = self._read()
            for item in state["bookings"]:
                if item["id"] == booking_id:
                    return Booking(**item)
            return None

    def confirm_booking(self, booking_id: int, decided_at: datetime) -> Booking:
        with self.lock:
            state = self._read()
            booking_item = next((item for item in state["bookings"] if item["id"] == booking_id), None)
            if booking_item is None:
                raise ValueError("Запись не найдена.")
            if booking_item["status"] != "pending":
                raise ValueError("Эту запись уже нельзя подтвердить.")

            slot_item = next((item for item in state["slots"] if item["id"] == booking_item["slot_id"]), None)
            if slot_item is None:
                raise ValueError("Слот записи не найден.")

            booking_item["status"] = "confirmed"
            booking_item["decided_at"] = to_iso(decided_at)
            slot_item["status"] = "booked"
            self._write(state)
            return Booking(**booking_item)

    def reject_booking(self, booking_id: int, decided_at: datetime, master_comment: str = "") -> Booking:
        with self.lock:
            state = self._read()
            booking_item = next((item for item in state["bookings"] if item["id"] == booking_id), None)
            if booking_item is None:
                raise ValueError("Запись не найдена.")
            if booking_item["status"] != "pending":
                raise ValueError("Эту запись уже нельзя отклонить.")

            slot_item = next((item for item in state["slots"] if item["id"] == booking_item["slot_id"]), None)
            if slot_item is None:
                raise ValueError("Слот записи не найден.")

            booking_item["status"] = "rejected"
            booking_item["decided_at"] = to_iso(decided_at)
            booking_item["master_comment"] = master_comment.strip()
            slot_item["status"] = "open"
            slot_item["booking_id"] = None
            self._write(state)
            return Booking(**booking_item)

    def cancel_booking(self, booking_id: int, client_chat_id: int, decided_at: datetime) -> Booking:
        with self.lock:
            state = self._read()
            booking_item = next((item for item in state["bookings"] if item["id"] == booking_id), None)
            if booking_item is None:
                raise ValueError("Запись не найдена.")
            if booking_item["client_chat_id"] != client_chat_id:
                raise ValueError("Эту запись нельзя отменить из этого чата.")
            if booking_item["status"] not in {"pending", "confirmed"}:
                raise ValueError("Эту запись уже нельзя отменить.")

            slot_item = next((item for item in state["slots"] if item["id"] == booking_item["slot_id"]), None)
            if slot_item is not None:
                slot_item["status"] = "open"
                slot_item["booking_id"] = None

            booking_item["status"] = "cancelled"
            booking_item["decided_at"] = to_iso(decided_at)
            self._write(state)
            return Booking(**booking_item)

    def list_pending_bookings(self) -> list[Booking]:
        with self.lock:
            state = self._read()
            bookings = [Booking(**item) for item in state["bookings"] if item["status"] == "pending"]
            bookings.sort(key=lambda booking: booking.created_at)
            return bookings

    def list_client_bookings(self, client_chat_id: int, now_dt: datetime) -> list[Booking]:
        with self.lock:
            state = self._read()
            slot_map = {item["id"]: item for item in state["slots"]}
            bookings = []
            for item in state["bookings"]:
                if item["client_chat_id"] != client_chat_id:
                    continue
                slot_item = slot_map.get(item["slot_id"])
                if slot_item is None:
                    continue
                if from_iso(slot_item["start_at"]) < now_dt and item["status"] in {"cancelled", "rejected"}:
                    continue
                bookings.append(Booking(**item))
            bookings.sort(key=lambda booking: slot_map[booking.slot_id]["start_at"])
            return bookings

    def list_schedule_for_day(self, day_value: str, timezone_name: str) -> list[Booking]:
        with self.lock:
            state = self._read()
            slot_map = {item["id"]: item for item in state["slots"]}
            bookings = []
            for item in state["bookings"]:
                slot_item = slot_map.get(item["slot_id"])
                if slot_item is None:
                    continue
                if date_key(slot_item["start_at"], timezone_name) != day_value:
                    continue
                if item["status"] not in {"pending", "confirmed"}:
                    continue
                bookings.append(Booking(**item))
            bookings.sort(key=lambda booking: slot_map[booking.slot_id]["start_at"])
            return bookings

    def collect_due_reminders(self, now_dt: datetime) -> list[Booking]:
        with self.lock:
            state = self._read()
            slot_map = {item["id"]: item for item in state["slots"]}
            reminders: list[Booking] = []
            changed = False

            for item in state["bookings"]:
                if item["status"] != "confirmed":
                    continue
                slot_item = slot_map.get(item["slot_id"])
                if slot_item is None:
                    continue
                start_at = from_iso(slot_item["start_at"])
                remaining = start_at - now_dt
                if remaining.total_seconds() <= 0:
                    continue

                if remaining <= timedelta(hours=2) and not item.get("reminder_2h_sent", False):
                    item["reminder_2h_sent"] = True
                    reminders.append(Booking(**item))
                    changed = True
                    continue

                if remaining <= timedelta(hours=24) and not item.get("reminder_24h_sent", False):
                    item["reminder_24h_sent"] = True
                    reminders.append(Booking(**item))
                    changed = True

            if changed:
                self._write(state)

            reminders.sort(key=lambda booking: slot_map[booking.slot_id]["start_at"])
            return reminders
