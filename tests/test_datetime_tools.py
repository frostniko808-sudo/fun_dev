from unittest import TestCase

from bot.datetime_tools import date_key, format_day_label, parse_local_datetime, slot_duration_minutes, to_iso


class DatetimeToolTests(TestCase):
    def test_parse_local_datetime_supports_both_formats(self):
        first = parse_local_datetime("2026-05-03 14:30", "Europe/Moscow")
        second = parse_local_datetime("03.05.2026 14:30", "Europe/Moscow")

        self.assertIsNotNone(first)
        self.assertIsNotNone(second)
        self.assertEqual(first.hour, 14)
        self.assertEqual(second.day, 3)

    def test_date_key_and_label(self):
        dt = parse_local_datetime("2026-05-03 14:30", "Europe/Moscow")
        self.assertEqual(date_key(dt, "Europe/Moscow"), "20260503")
        self.assertTrue(format_day_label(dt, "Europe/Moscow").startswith("Вс"))

    def test_slot_duration_minutes(self):
        start = parse_local_datetime("2026-05-03 14:30", "Europe/Moscow")
        end = parse_local_datetime("2026-05-03 16:00", "Europe/Moscow")
        self.assertEqual(slot_duration_minutes(to_iso(start), to_iso(end)), 90)
