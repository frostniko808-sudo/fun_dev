from __future__ import annotations

from pathlib import Path
from threading import RLock
import json
import time

from bot.types import Note, Reminder


class JsonStorage:
    def __init__(self, path: Path):
        self.path = path
        self.lock = RLock()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self._write(self._empty_state())

    def _empty_state(self) -> dict:
        return {"notes": {}, "reminders": []}

    def _read(self) -> dict:
        if not self.path.exists():
            return self._empty_state()
        with self.path.open("r", encoding="utf-8") as handle:
            return json.load(handle)

    def _write(self, payload: dict) -> None:
        with self.path.open("w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)

    def add_note(self, chat_id: int, text: str) -> Note:
        with self.lock:
            state = self._read()
            key = str(chat_id)
            chat_notes = state["notes"].setdefault(key, [])
            next_id = max((item["id"] for item in chat_notes), default=0) + 1
            note = Note(id=next_id, text=text.strip(), created_at=time.time())
            chat_notes.append(note.to_dict())
            self._write(state)
            return note

    def list_notes(self, chat_id: int) -> list[Note]:
        with self.lock:
            state = self._read()
            items = state["notes"].get(str(chat_id), [])
            return [Note(**item) for item in items]

    def clear_notes(self, chat_id: int) -> int:
        with self.lock:
            state = self._read()
            key = str(chat_id)
            count = len(state["notes"].get(key, []))
            state["notes"][key] = []
            self._write(state)
            return count

    def add_reminder(self, chat_id: int, text: str, due_at: float, kind: str = "reminder") -> Reminder:
        with self.lock:
            state = self._read()
            reminders = state["reminders"]
            next_id = max((item["id"] for item in reminders), default=0) + 1
            reminder = Reminder(
                id=next_id,
                chat_id=chat_id,
                text=text.strip(),
                due_at=due_at,
                created_at=time.time(),
                sent=False,
                kind=kind,
            )
            reminders.append(reminder.to_dict())
            reminders.sort(key=lambda item: item["due_at"])
            self._write(state)
            return reminder

    def list_pending_reminders(self, chat_id: int) -> list[Reminder]:
        with self.lock:
            state = self._read()
            reminders = [
                Reminder(**item)
                for item in state["reminders"]
                if item["chat_id"] == chat_id and not item.get("sent", False)
            ]
            return sorted(reminders, key=lambda reminder: reminder.due_at)

    def pop_due_reminders(self, now_ts: float | None = None) -> list[Reminder]:
        with self.lock:
            state = self._read()
            now_ts = now_ts or time.time()
            due: list[Reminder] = []
            changed = False

            for item in state["reminders"]:
                if not item.get("sent", False) and item["due_at"] <= now_ts:
                    item["sent"] = True
                    due.append(Reminder(**item))
                    changed = True

            if changed:
                self._write(state)

            return sorted(due, key=lambda reminder: reminder.due_at)

    def chat_snapshot(self, chat_id: int) -> dict[str, int]:
        notes = self.list_notes(chat_id)
        reminders = self.list_pending_reminders(chat_id)
        return {"notes": len(notes), "reminders": len(reminders)}
