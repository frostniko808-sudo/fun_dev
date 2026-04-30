from __future__ import annotations

from datetime import datetime
import time

from bot.config import Config
from bot.storage import JsonStorage
from bot.telegram_api import TelegramAPI
from bot.text_tools import list_operations, run_text_tool
from bot.time_parser import humanize_duration, split_duration_and_text


class BotHandlers:
    def __init__(self, config: Config, api: TelegramAPI, storage: JsonStorage):
        self.config = config
        self.api = api
        self.storage = storage

    def sync_bot_profile(self) -> None:
        self.api.set_my_commands(self.command_definitions())
        self.api.set_my_description(self.config.bot_description)
        self.api.set_my_short_description(self.config.bot_short_description)

    def command_definitions(self) -> list[dict[str, str]]:
        return [
            {"command": "start", "description": "Open the bot and see the welcome guide"},
            {"command": "help", "description": "Show all supported commands"},
            {"command": "menu", "description": "Open the interactive command menu"},
            {"command": "status", "description": "Show note and reminder counters"},
            {"command": "note", "description": "Save a quick note"},
            {"command": "notes", "description": "List saved notes"},
            {"command": "clear_notes", "description": "Delete all notes in this chat"},
            {"command": "remind", "description": "Create a reminder with a duration"},
            {"command": "reminders", "description": "List pending reminders"},
            {"command": "focus", "description": "Create a focus timer"},
            {"command": "tool", "description": "Run text utilities like upper, slug, or stats"},
        ]

    def handle_update(self, update: dict) -> None:
        if "callback_query" in update:
            self._handle_callback(update["callback_query"])
            return

        message = update.get("message")
        if message:
            self._handle_message(message)

    def _handle_callback(self, callback_query: dict) -> None:
        data = callback_query.get("data", "")
        chat_id = callback_query["message"]["chat"]["id"]
        message_id = callback_query["message"]["message_id"]
        callback_id = callback_query["id"]

        menu_map = {
            "menu:notes": self._notes_menu_text(),
            "menu:reminders": self._reminders_menu_text(),
            "menu:tools": self._tools_menu_text(),
            "menu:about": self._about_menu_text(),
        }
        text = menu_map.get(data, "Unknown menu action.")

        self.api.answer_callback_query(callback_id, "Updated")
        self.api.edit_message_text(chat_id, message_id, text, reply_markup=self._menu_markup())

    def _handle_message(self, message: dict) -> None:
        chat_id = message["chat"]["id"]
        text = (message.get("text") or "").strip()
        if not text:
            self.api.send_message(chat_id, "I work best with text commands. Try /help.")
            return

        lowered = text.lower()
        if lowered.startswith("note:"):
            note_text = text.split(":", 1)[1].strip()
            self._save_note(chat_id, note_text)
            return

        if lowered.startswith("remind "):
            self._create_reminder(chat_id, text[7:].strip(), kind="reminder")
            return

        if text.startswith("/"):
            command, _, rest = text.partition(" ")
            command_name = command.split("@", 1)[0].lower()
            args = rest.strip()
            self._dispatch_command(chat_id, command_name, args)
            return

        self.api.send_message(
            chat_id,
            "OrbitDesk Bot is ready. Use /menu for quick actions or /help for the full command list.",
        )

    def _dispatch_command(self, chat_id: int, command: str, args: str) -> None:
        handlers = {
            "/start": lambda: self.api.send_message(chat_id, self._start_text(), reply_markup=self._menu_markup()),
            "/help": lambda: self.api.send_message(chat_id, self._help_text()),
            "/menu": lambda: self.api.send_message(chat_id, self._about_menu_text(), reply_markup=self._menu_markup()),
            "/status": lambda: self.api.send_message(chat_id, self._status_text(chat_id)),
            "/note": lambda: self._save_note(chat_id, args),
            "/notes": lambda: self.api.send_message(chat_id, self._list_notes_text(chat_id)),
            "/clear_notes": lambda: self.api.send_message(chat_id, self._clear_notes(chat_id)),
            "/remind": lambda: self._create_reminder(chat_id, args, kind="reminder"),
            "/reminders": lambda: self.api.send_message(chat_id, self._list_reminders_text(chat_id)),
            "/focus": lambda: self._create_reminder(chat_id, args, kind="focus"),
            "/tool": lambda: self.api.send_message(chat_id, self._run_tool(args)),
        }

        action = handlers.get(command)
        if action is None:
            self.api.send_message(chat_id, f"Unknown command: {command}\nUse /help to see available commands.")
            return
        action()

    def _save_note(self, chat_id: int, text: str) -> None:
        cleaned = text.strip()
        if not cleaned:
            self.api.send_message(chat_id, "Usage: /note <text>\nExample: /note Send invoice tomorrow")
            return
        note = self.storage.add_note(chat_id, cleaned)
        self.api.send_message(chat_id, f"Saved note #{note.id}: {note.text}")

    def _clear_notes(self, chat_id: int) -> str:
        removed = self.storage.clear_notes(chat_id)
        return f"Removed {removed} notes from this chat."

    def _create_reminder(self, chat_id: int, args: str, kind: str) -> None:
        parsed = split_duration_and_text(args)
        if parsed is None:
            command = "/focus" if kind == "focus" else "/remind"
            example = "/focus 25m finish homepage copy" if kind == "focus" else "/remind 1h30m call the client"
            self.api.send_message(chat_id, f"Usage: {command} <duration> <text>\nExample: {example}")
            return

        duration_seconds, text = parsed
        due_at = time.time() + duration_seconds
        reminder_text = text
        if kind == "focus":
            reminder_text = f"Focus session complete: {text}"

        reminder = self.storage.add_reminder(chat_id, reminder_text, due_at=due_at, kind=kind)
        due_human = datetime.fromtimestamp(reminder.due_at).strftime("%Y-%m-%d %H:%M:%S")
        prefix = "Focus timer created" if kind == "focus" else "Reminder created"
        self.api.send_message(
            chat_id,
            f"{prefix}.\nID: {reminder.id}\nIn: {humanize_duration(duration_seconds)}\nAt: {due_human}\nText: {reminder.text}",
        )

    def _run_tool(self, args: str) -> str:
        if not args or args.lower() == "help":
            operations = ", ".join(list_operations())
            return f"Usage: /tool <operation> <text>\nAvailable operations: {operations}"

        operation, _, text = args.partition(" ")
        if not text.strip():
            return "Usage: /tool <operation> <text>\nExample: /tool slug Universal Telegram Assistant"

        try:
            return run_text_tool(operation, text)
        except ValueError as exc:
            return str(exc)

    def _status_text(self, chat_id: int) -> str:
        snapshot = self.storage.chat_snapshot(chat_id)
        return (
            "OrbitDesk status\n"
            f"- notes: {snapshot['notes']}\n"
            f"- pending reminders: {snapshot['reminders']}\n"
            f"- available text tools: {', '.join(list_operations())}"
        )

    def _list_notes_text(self, chat_id: int) -> str:
        notes = self.storage.list_notes(chat_id)
        if not notes:
            return "No notes yet. Try /note <text> or send `note: something important`."

        lines = ["Saved notes"]
        for note in notes:
            created = datetime.fromtimestamp(note.created_at).strftime("%Y-%m-%d %H:%M")
            lines.append(f"{note.id}. {note.text} ({created})")
        return "\n".join(lines)

    def _list_reminders_text(self, chat_id: int) -> str:
        reminders = self.storage.list_pending_reminders(chat_id)
        if not reminders:
            return "No pending reminders in this chat."

        lines = ["Pending reminders"]
        now_ts = time.time()
        for reminder in reminders:
            remaining = max(0, int(reminder.due_at - now_ts))
            due = datetime.fromtimestamp(reminder.due_at).strftime("%Y-%m-%d %H:%M")
            lines.append(
                f"{reminder.id}. [{reminder.kind}] in {humanize_duration(remaining)} at {due} -> {reminder.text}"
            )
        return "\n".join(lines)

    def _menu_markup(self) -> dict:
        return {
            "inline_keyboard": [
                [
                    {"text": "Notes", "callback_data": "menu:notes"},
                    {"text": "Reminders", "callback_data": "menu:reminders"},
                ],
                [
                    {"text": "Text tools", "callback_data": "menu:tools"},
                    {"text": "About", "callback_data": "menu:about"},
                ],
            ]
        }

    def _start_text(self) -> str:
        return (
            f"Welcome to {self.config.bot_name}.\n"
            "This is a modular Telegram utility bot for note capture, reminders, focus sessions, and text tools.\n\n"
            "Start with /menu or /help.\n"
            "Fast shortcut: send `note: buy domain name` to save a note instantly."
        )

    def _help_text(self) -> str:
        return (
            "OrbitDesk Bot commands\n"
            "/start - welcome message\n"
            "/help - full command guide\n"
            "/menu - interactive inline menu\n"
            "/status - notes and reminder counters\n"
            "/note <text> - save a note\n"
            "/notes - list notes\n"
            "/clear_notes - delete all notes\n"
            "/remind <duration> <text> - schedule a reminder\n"
            "/focus <duration> <task> - schedule a focus session\n"
            "/reminders - list pending reminders\n"
            "/tool <operation> <text> - run a text utility\n\n"
            "Duration examples: 45m, 1h30m, 2d4h"
        )

    def _notes_menu_text(self) -> str:
        return (
            "Notes mode\n"
            "- /note <text> saves a note\n"
            "- /notes lists saved notes\n"
            "- /clear_notes removes all notes\n"
            "- shortcut: note: your idea"
        )

    def _reminders_menu_text(self) -> str:
        return (
            "Reminders mode\n"
            "- /remind 15m stretch\n"
            "- /focus 25m write report\n"
            "- /reminders shows active timers\n"
            "- duration format supports 10m, 1h30m, 2d"
        )

    def _tools_menu_text(self) -> str:
        return (
            "Text tools\n"
            "- upper\n"
            "- lower\n"
            "- title\n"
            "- clean\n"
            "- reverse\n"
            "- slug\n"
            "- stats\n\n"
            "Example: /tool stats hello world"
        )

    def _about_menu_text(self) -> str:
        return (
            "OrbitDesk Bot\n"
            "A lightweight Telegram assistant built without heavy frameworks.\n"
            "It combines notes, reminders, focus timers, and text helpers in one clean codebase."
        )
