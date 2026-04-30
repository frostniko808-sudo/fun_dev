from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import os

from bot.env_loader import load_env_file


@dataclass(slots=True)
class Config:
    token: str
    bot_name: str
    studio_name: str
    timezone: str
    master_chat_ids: tuple[int, ...]
    poll_timeout: int
    reminder_tick: int
    data_path: Path
    studio_address: str
    studio_contact: str
    studio_policy: str
    api_base: str = "https://api.telegram.org"

    @classmethod
    def from_env(cls) -> "Config":
        load_env_file()

        token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
        if not token:
            raise ValueError("TELEGRAM_BOT_TOKEN is required. Copy .env.example to .env and fill it in.")

        data_path = Path(os.getenv("BOT_DATA_PATH", "storage/bot_state.json"))
        master_chat_ids_raw = os.getenv("MASTER_CHAT_IDS", "").strip()
        master_chat_ids = tuple(
            int(chunk.strip())
            for chunk in master_chat_ids_raw.split(",")
            if chunk.strip()
        )
        return cls(
            token=token,
            bot_name=os.getenv("BOT_NAME", "StudioFlow Beauty Bot").strip(),
            studio_name=os.getenv("STUDIO_NAME", "StudioFlow Beauty").strip(),
            timezone=os.getenv("BOT_TIMEZONE", "Europe/Moscow").strip(),
            master_chat_ids=master_chat_ids,
            poll_timeout=int(os.getenv("BOT_POLL_TIMEOUT", "25")),
            reminder_tick=int(os.getenv("BOT_REMINDER_TICK", "60")),
            data_path=data_path,
            studio_address=os.getenv("STUDIO_ADDRESS", "Адрес не указан").strip(),
            studio_contact=os.getenv("STUDIO_CONTACT", "@your_studio").strip(),
            studio_policy=os.getenv(
                "STUDIO_POLICY",
                "Отмена записи желательна минимум за 12 часов до визита.",
            ).strip(),
        )
