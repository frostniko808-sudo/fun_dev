from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from bot.datetime_tools import parse_local_datetime
from bot.storage import JsonStorage


class StorageTests(TestCase):
    def test_booking_lifecycle(self):
        with TemporaryDirectory() as tmp_dir:
            storage = JsonStorage(Path(tmp_dir) / "state.json")
            service = storage.add_service("Маникюр", 90, "3500 ₽", "Снятие и покрытие")
            start_at = parse_local_datetime("2026-05-04 12:00", "Europe/Moscow")
            slot = storage.add_slot(start_at, 90, "Дневное окно")

            booking = storage.create_booking(
                slot_id=slot.id,
                service=service,
                client_chat_id=1001,
                client_name="Анна",
                client_username="anna_test",
                created_at=parse_local_datetime("2026-05-01 10:00", "Europe/Moscow"),
            )
            self.assertEqual(storage.get_slot(slot.id).status, "held")

            confirmed = storage.confirm_booking(booking.id, parse_local_datetime("2026-05-01 10:05", "Europe/Moscow"))
            self.assertEqual(confirmed.status, "confirmed")
            self.assertEqual(storage.get_slot(slot.id).status, "booked")

    def test_reject_returns_slot_back(self):
        with TemporaryDirectory() as tmp_dir:
            storage = JsonStorage(Path(tmp_dir) / "state.json")
            service = storage.add_service("Брови", 60, "2000 ₽", "Коррекция и окрашивание")
            slot = storage.add_slot(parse_local_datetime("2026-05-04 15:00", "Europe/Moscow"), 60, "")
            booking = storage.create_booking(
                slot.id,
                service,
                1002,
                "Мария",
                "maria_test",
                parse_local_datetime("2026-05-01 11:00", "Europe/Moscow"),
            )

            rejected = storage.reject_booking(booking.id, parse_local_datetime("2026-05-01 11:05", "Europe/Moscow"))
            self.assertEqual(rejected.status, "rejected")
            self.assertEqual(storage.get_slot(slot.id).status, "open")
