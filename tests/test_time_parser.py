from unittest import TestCase

from bot.time_parser import humanize_duration, parse_duration, split_duration_and_text


class TimeParserTests(TestCase):
    def test_parse_duration_supports_compound_values(self):
        self.assertEqual(parse_duration("1h30m"), 5400)
        self.assertEqual(parse_duration("2d 4h"), 187200)

    def test_parse_duration_rejects_invalid_input(self):
        self.assertIsNone(parse_duration("tomorrow"))
        self.assertIsNone(parse_duration("15"))
        self.assertIsNone(parse_duration("1hour"))

    def test_split_duration_and_text(self):
        self.assertEqual(split_duration_and_text("45m deploy release"), (2700, "deploy release"))

    def test_humanize_duration(self):
        self.assertEqual(humanize_duration(5400), "1h 30m")
        self.assertEqual(humanize_duration(59), "59s")
