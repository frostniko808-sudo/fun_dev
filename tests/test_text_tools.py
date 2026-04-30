from unittest import TestCase

from bot.text_tools import run_text_tool


class TextToolTests(TestCase):
    def test_upper(self):
        self.assertEqual(run_text_tool("upper", "hello"), "HELLO")

    def test_clean(self):
        self.assertEqual(run_text_tool("clean", "  hello   world \n"), "hello world")

    def test_slug(self):
        self.assertEqual(run_text_tool("slug", "Universal Telegram Assistant"), "universal-telegram-assistant")

    def test_stats(self):
        result = run_text_tool("stats", "hello world")
        self.assertIn("characters: 11", result)
        self.assertIn("words: 2", result)
