from __future__ import annotations

from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import json


class TelegramAPIError(RuntimeError):
    """Raised when the Telegram Bot API returns an error."""


class TelegramAPI:
    def __init__(self, token: str, api_base: str = "https://api.telegram.org"):
        self.base_url = f"{api_base}/bot{token}"

    def _request(self, method: str, payload: dict | None = None, timeout: int = 30):
        request_payload = json.dumps(payload or {}).encode("utf-8")
        request = Request(
            url=f"{self.base_url}/{method}",
            data=request_payload,
            headers={"Content-Type": "application/json; charset=utf-8"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=timeout) as response:
                raw = response.read().decode("utf-8")
        except HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise TelegramAPIError(f"Telegram HTTP error {exc.code}: {body}") from exc
        except URLError as exc:
            raise TelegramAPIError(f"Telegram network error: {exc.reason}") from exc

        data = json.loads(raw)
        if not data.get("ok"):
            raise TelegramAPIError(data.get("description", "Unknown Telegram API error"))
        return data["result"]

    def get_me(self) -> dict:
        return self._request("getMe")

    def get_updates(self, offset: int | None, timeout: int, allowed_updates: list[str] | None = None) -> list[dict]:
        return self._request(
            "getUpdates",
            payload={
                "offset": offset,
                "timeout": timeout,
                "allowed_updates": allowed_updates or ["message", "callback_query"],
            },
            timeout=timeout + 10,
        )

    def send_message(
        self,
        chat_id: int,
        text: str,
        reply_markup: dict | None = None,
        reply_to_message_id: int | None = None,
    ) -> dict:
        payload = {"chat_id": chat_id, "text": text}
        if reply_markup is not None:
            payload["reply_markup"] = reply_markup
        if reply_to_message_id is not None:
            payload["reply_parameters"] = {"message_id": reply_to_message_id}
        return self._request("sendMessage", payload=payload)

    def edit_message_text(self, chat_id: int, message_id: int, text: str, reply_markup: dict | None = None) -> dict:
        payload = {"chat_id": chat_id, "message_id": message_id, "text": text}
        if reply_markup is not None:
            payload["reply_markup"] = reply_markup
        return self._request("editMessageText", payload=payload)

    def answer_callback_query(self, callback_query_id: str, text: str = "") -> bool:
        return self._request("answerCallbackQuery", payload={"callback_query_id": callback_query_id, "text": text})

    def set_my_commands(self, commands: list[dict]) -> bool:
        return self._request("setMyCommands", payload={"commands": commands})

    def set_my_description(self, description: str) -> bool:
        return self._request("setMyDescription", payload={"description": description})

    def set_my_short_description(self, short_description: str) -> bool:
        return self._request("setMyShortDescription", payload={"short_description": short_description})
