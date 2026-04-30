from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import os

from bot.env_loader import load_env_file


@dataclass(slots=True)
class Config:
    token: str
    bot_name: str
    bot_short_description: str
    bot_description: str
    poll_timeout: int
    reminder_tick: int
    data_path: Path
    api_base: str = "https://api.telegram.org"

    @classmethod
    def from_env(cls) -> "Config":
        load_env_file()

        token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
        if not token:
            raise ValueError("TELEGRAM_BOT_TOKEN is required. Copy .env.example to .env and fill it in.")

        data_path = Path(os.getenv("BOT_DATA_PATH", "storage/bot_state.json"))
        return cls(
            token=token,
            bot_name=os.getenv("BOT_NAME", "OrbitDesk Bot").strip(),
            bot_short_description=os.getenv(
                "BOT_SHORT_DESCRIPTION",
                "Universal helper bot for notes, reminders, focus sessions, and text tools.",
            ).strip(),
            bot_description=os.getenv(
                "BOT_DESCRIPTION",
                "OrbitDesk Bot helps capture notes, schedule reminders, run focus timers, and transform text.",
            ).strip(),
            poll_timeout=int(os.getenv("BOT_POLL_TIMEOUT", "25")),
            reminder_tick=int(os.getenv("BOT_REMINDER_TICK", "2")),
            data_path=data_path,
        )
