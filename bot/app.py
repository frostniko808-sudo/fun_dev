from __future__ import annotations

from threading import Event, Thread
import time

from bot.config import Config
from bot.handlers import BeautyBotHandlers
from bot.storage import JsonStorage
from bot.telegram_api import TelegramAPI, TelegramAPIError


class StudioFlowBeautyBotApp:
    def __init__(self, config: Config):
        self.config = config
        self.api = TelegramAPI(config.token, api_base=config.api_base)
        self.storage = JsonStorage(config.data_path)
        self.handlers = BeautyBotHandlers(config, self.api, self.storage)
        self.stop_event = Event()

    def run(self) -> None:
        me = self.api.get_me()
        print(f"Starting {me['username']} ({me['id']})")
        if not self.config.master_chat_ids:
            print("Warning: MASTER_CHAT_IDS is empty. Client bookings will not be confirmable.")

        self.handlers.sync_bot_profile()

        reminder_thread = Thread(target=self._reminder_loop, name="booking-reminder-loop", daemon=True)
        reminder_thread.start()

        offset: int | None = None
        try:
            while not self.stop_event.is_set():
                try:
                    updates = self.api.get_updates(
                        offset=offset,
                        timeout=self.config.poll_timeout,
                        allowed_updates=["message", "callback_query"],
                    )
                    for update in updates:
                        offset = update["update_id"] + 1
                        self.handlers.handle_update(update)
                except TelegramAPIError as exc:
                    print(f"Polling error: {exc}")
                    time.sleep(3)
        except KeyboardInterrupt:
            print("Shutting down StudioFlow Beauty Bot.")
            self.stop_event.set()

    def _reminder_loop(self) -> None:
        while not self.stop_event.is_set():
            try:
                self.handlers.process_due_reminders()
            except TelegramAPIError as exc:
                print(f"Reminder loop error: {exc}")
            finally:
                self.stop_event.wait(self.config.reminder_tick)


def main() -> None:
    config = Config.from_env()
    app = StudioFlowBeautyBotApp(config)
    app.run()
