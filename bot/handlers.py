from __future__ import annotations

from datetime import datetime

from bot.config import Config
from bot.datetime_tools import (
    date_key,
    format_datetime,
    format_day_label,
    format_time,
    from_iso,
    now_local,
    parse_local_date,
    parse_local_datetime,
)
from bot.storage import JsonStorage
from bot.telegram_api import TelegramAPI, TelegramAPIError
from bot.types import Booking, Service, Slot


class BeautyBotHandlers:
    def __init__(self, config: Config, api: TelegramAPI, storage: JsonStorage):
        self.config = config
        self.api = api
        self.storage = storage

    def sync_bot_profile(self) -> None:
        self.api.set_my_commands(self.command_definitions())
        self.api.set_my_description(
            "Telegram-бот записи для мастера красоты: услуги, свободное время, заявки и подтверждения."
        )
        self.api.set_my_short_description("Запись к мастеру красоты через Telegram.")

    def command_definitions(self) -> list[dict[str, str]]:
        return [
            {"command": "start", "description": "Главное меню"},
            {"command": "book", "description": "Записаться на услугу"},
            {"command": "services", "description": "Показать услуги"},
            {"command": "my", "description": "Мои записи"},
            {"command": "profile", "description": "Контакты и правила"},
            {"command": "whoami", "description": "Показать chat id"},
            {"command": "master", "description": "Команды мастера"},
            {"command": "service_add", "description": "Добавить услугу"},
            {"command": "slot_add", "description": "Добавить окно времени"},
            {"command": "pending", "description": "Заявки на подтверждение"},
            {"command": "schedule", "description": "Расписание на день"},
        ]

    def is_master(self, chat_id: int) -> bool:
        return chat_id in self.config.master_chat_ids

    def handle_update(self, update: dict) -> None:
        if "callback_query" in update:
            self._handle_callback(update["callback_query"])
            return

        message = update.get("message")
        if message:
            self._handle_message(message)

    def process_due_reminders(self) -> None:
        now_dt = now_local(self.config.timezone)
        reminders = self.storage.collect_due_reminders(now_dt)
        for booking in reminders:
            slot = self.storage.get_slot(booking.slot_id)
            if slot is None:
                continue

            start_at = from_iso(slot.start_at)
            remaining_hours = (start_at - now_dt).total_seconds() / 3600
            prefix = "Напоминание: запись уже скоро." if remaining_hours <= 2 else "Напоминание о предстоящем визите."
            text = (
                f"{prefix}\n"
                f"Услуга: {booking.service_name}\n"
                f"Когда: {format_datetime(slot.start_at, self.config.timezone)}\n"
                f"Стоимость: {booking.service_price}\n"
                f"Контакт: {self.config.studio_contact}"
            )
            self.api.send_message(booking.client_chat_id, text)

    def _handle_message(self, message: dict) -> None:
        chat_id = message["chat"]["id"]
        text = (message.get("text") or "").strip()
        if not text:
            self.api.send_message(chat_id, "Пока я работаю только с текстовыми командами. Начни с /start.")
            return

        if not text.startswith("/"):
            self.api.send_message(chat_id, "Открой /start и выбери действие в меню.")
            return

        command, _, rest = text.partition(" ")
        command_name = command.split("@", 1)[0].lower()
        args = rest.strip()
        self._dispatch_command(chat_id, message.get("from", {}), command_name, args)

    def _dispatch_command(self, chat_id: int, user: dict, command: str, args: str) -> None:
        handlers = {
            "/start": lambda: self._send_main_menu(chat_id),
            "/book": lambda: self._send_service_picker(chat_id),
            "/services": lambda: self._send_services_overview(chat_id),
            "/my": lambda: self._send_my_bookings(chat_id),
            "/profile": lambda: self.api.send_message(chat_id, self._profile_text()),
            "/whoami": lambda: self.api.send_message(chat_id, self._whoami_text(chat_id)),
            "/master": lambda: self._send_master_help(chat_id),
            "/service_add": lambda: self._master_add_service(chat_id, args),
            "/service_on": lambda: self._master_toggle_service(chat_id, args, True),
            "/service_off": lambda: self._master_toggle_service(chat_id, args, False),
            "/slot_add": lambda: self._master_add_slot(chat_id, args),
            "/slot_bulk": lambda: self._master_add_bulk_slots(chat_id, args),
            "/slots": lambda: self._master_list_slots(chat_id),
            "/pending": lambda: self._master_list_pending(chat_id),
            "/schedule": lambda: self._master_schedule(chat_id, args),
        }

        action = handlers.get(command)
        if action is None:
            self.api.send_message(chat_id, f"Неизвестная команда: {command}\nИспользуй /start.")
            return
        action()

    def _handle_callback(self, callback_query: dict) -> None:
        data = callback_query.get("data", "")
        chat_id = callback_query["message"]["chat"]["id"]
        message_id = callback_query["message"]["message_id"]
        user = callback_query.get("from", {})

        if data == "menu:home":
            self._safe_answer(callback_query["id"])
            self._safe_edit(chat_id, message_id, self._welcome_text(chat_id), self._main_menu_markup())
            return

        if data == "menu:book":
            self._safe_answer(callback_query["id"])
            self._send_service_picker(chat_id, message_id=message_id)
            return

        if data == "menu:services":
            self._safe_answer(callback_query["id"])
            self._safe_edit(chat_id, message_id, self._services_text(), self._services_markup())
            return

        if data == "menu:profile":
            self._safe_answer(callback_query["id"])
            self._safe_edit(chat_id, message_id, self._profile_text(), self._back_home_markup())
            return

        if data == "menu:my":
            self._safe_answer(callback_query["id"])
            self._send_my_bookings(chat_id, message_id=message_id)
            return

        if data.startswith("svc:"):
            self._safe_answer(callback_query["id"])
            service_id = int(data.split(":")[1])
            self._send_available_days(chat_id, message_id, service_id)
            return

        if data.startswith("day:"):
            self._safe_answer(callback_query["id"])
            _, service_id_raw, day_value = data.split(":")
            self._send_available_slots(chat_id, message_id, int(service_id_raw), day_value)
            return

        if data.startswith("slot:"):
            self._safe_answer(callback_query["id"])
            _, service_id_raw, slot_id_raw = data.split(":")
            self._send_slot_preview(chat_id, message_id, int(service_id_raw), int(slot_id_raw))
            return

        if data.startswith("book:"):
            _, service_id_raw, slot_id_raw = data.split(":")
            self._client_create_booking(callback_query["id"], chat_id, message_id, user, int(service_id_raw), int(slot_id_raw))
            return

        if data.startswith("mc:"):
            self._master_confirm_booking(callback_query["id"], chat_id, message_id, int(data.split(":")[1]))
            return

        if data.startswith("mr:"):
            self._master_reject_booking(callback_query["id"], chat_id, message_id, int(data.split(":")[1]))
            return

        if data.startswith("bc:"):
            self._client_cancel_booking(callback_query["id"], chat_id, message_id, int(data.split(":")[1]))
            return

        self._safe_answer(callback_query["id"], "Неизвестное действие.")

    def _send_main_menu(self, chat_id: int) -> None:
        self.api.send_message(chat_id, self._welcome_text(chat_id), reply_markup=self._main_menu_markup())

    def _send_service_picker(self, chat_id: int, message_id: int | None = None) -> None:
        services = self.storage.list_services(active_only=True)
        if not services:
            text = "Пока нет опубликованных услуг. Напиши мастеру напрямую: " + self.config.studio_contact
            if message_id is None:
                self.api.send_message(chat_id, text, reply_markup=self._back_home_markup())
            else:
                self._safe_edit(chat_id, message_id, text, self._back_home_markup())
            return

        text = "Выбери услугу, чтобы посмотреть свободное время."
        markup = self._service_picker_markup(services)
        if message_id is None:
            self.api.send_message(chat_id, text, reply_markup=markup)
        else:
            self._safe_edit(chat_id, message_id, text, markup)

    def _send_services_overview(self, chat_id: int) -> None:
        self.api.send_message(chat_id, self._services_text(), reply_markup=self._services_markup())

    def _send_available_days(self, chat_id: int, message_id: int, service_id: int) -> None:
        service = self.storage.get_service(service_id)
        if service is None or not service.active:
            self._safe_edit(chat_id, message_id, "Эта услуга больше недоступна.", self._back_to_services_markup())
            return

        days = self.storage.list_available_days_for_service(
            service.duration_minutes,
            now_local(self.config.timezone),
            self.config.timezone,
        )
        if not days:
            text = (
                f"Для услуги «{service.name}» пока нет свободных окон.\n"
                f"Свяжись с мастером: {self.config.studio_contact}"
            )
            self._safe_edit(chat_id, message_id, text, self._back_to_services_markup())
            return

        text = (
            f"Услуга: {service.name}\n"
            f"Длительность: {service.duration_minutes} мин\n"
            f"Стоимость: {service.price}\n\n"
            "Выбери удобную дату."
        )
        self._safe_edit(chat_id, message_id, text, self._days_markup(service_id, days))

    def _send_available_slots(self, chat_id: int, message_id: int, service_id: int, day_value: str) -> None:
        service = self.storage.get_service(service_id)
        if service is None or not service.active:
            self._safe_edit(chat_id, message_id, "Услуга не найдена.", self._back_to_services_markup())
            return

        slots = self.storage.list_open_slots_for_service(
            service.duration_minutes,
            now_local(self.config.timezone),
            self.config.timezone,
            day_value=day_value,
        )
        if not slots:
            self._safe_edit(
                chat_id,
                message_id,
                "На выбранную дату свободных окон уже нет. Выбери другую дату.",
                self._days_markup(
                    service_id,
                    self.storage.list_available_days_for_service(
                        service.duration_minutes,
                        now_local(self.config.timezone),
                        self.config.timezone,
                    ),
                ),
            )
            return

        text = f"Услуга: {service.name}\nДата: {format_day_label(slots[0].start_at, self.config.timezone)}\n\nВыбери время."
        self._safe_edit(chat_id, message_id, text, self._slots_markup(service_id, slots))

    def _send_slot_preview(self, chat_id: int, message_id: int, service_id: int, slot_id: int) -> None:
        service = self.storage.get_service(service_id)
        slot = self.storage.get_slot(slot_id)
        if service is None or slot is None or slot.status != "open":
            self._safe_edit(chat_id, message_id, "Это окно уже недоступно. Выбери другое время.", self._back_to_services_markup())
            return

        text = (
            f"Проверь запись\n\n"
            f"Студия: {self.config.studio_name}\n"
            f"Услуга: {service.name}\n"
            f"Когда: {format_datetime(slot.start_at, self.config.timezone)}\n"
            f"Длительность: {service.duration_minutes} мин\n"
            f"Стоимость: {service.price}\n"
            f"Контакт: {self.config.studio_contact}"
        )
        if slot.note:
            text += f"\nКомментарий мастера: {slot.note}"
        self._safe_edit(chat_id, message_id, text, self._slot_preview_markup(service_id, slot_id, slot))

    def _client_create_booking(
        self,
        callback_id: str,
        chat_id: int,
        message_id: int,
        user: dict,
        service_id: int,
        slot_id: int,
    ) -> None:
        if not self.config.master_chat_ids:
            self._safe_answer(callback_id, "Мастер ещё не настроил приём заявок.")
            return

        service = self.storage.get_service(service_id)
        if service is None:
            self._safe_answer(callback_id, "Услуга недоступна.")
            return

        client_name = self._display_name(user)
        client_username = user.get("username", "")
        try:
            booking = self.storage.create_booking(
                slot_id=slot_id,
                service=service,
                client_chat_id=chat_id,
                client_name=client_name,
                client_username=client_username,
                created_at=now_local(self.config.timezone),
            )
        except ValueError as exc:
            self._safe_answer(callback_id, str(exc))
            slot = self.storage.get_slot(slot_id)
            if slot is not None:
                self._send_available_slots(chat_id, message_id, service_id, date_key(slot.start_at, self.config.timezone))
            return

        self._safe_answer(callback_id, "Заявка отправлена мастеру.")
        slot = self.storage.get_slot(booking.slot_id)
        text = (
            "Заявка отправлена.\n"
            "Мастер подтвердит запись или отклонит её, если время уже неактуально.\n\n"
            f"Услуга: {booking.service_name}\n"
            f"Когда: {format_datetime(slot.start_at, self.config.timezone)}"
        )
        self._safe_edit(chat_id, message_id, text, self._after_booking_markup())

        master_text = self._master_booking_request_text(booking, slot)
        for master_chat_id in self.config.master_chat_ids:
            self.api.send_message(master_chat_id, master_text, reply_markup=self._master_decision_markup(booking.id))

    def _client_cancel_booking(self, callback_id: str, chat_id: int, message_id: int, booking_id: int) -> None:
        try:
            booking = self.storage.cancel_booking(booking_id, chat_id, now_local(self.config.timezone))
        except ValueError as exc:
            self._safe_answer(callback_id, str(exc))
            return

        self._safe_answer(callback_id, "Запись отменена.")
        for master_chat_id in self.config.master_chat_ids:
            self.api.send_message(
                master_chat_id,
                f"Клиент отменил запись.\n{self._booking_summary_line(booking)}",
            )
        self._send_my_bookings(chat_id, message_id=message_id)

    def _master_confirm_booking(self, callback_id: str, chat_id: int, message_id: int, booking_id: int) -> None:
        if not self.is_master(chat_id):
            self._safe_answer(callback_id, "Только мастер может подтвердить запись.")
            return

        try:
            booking = self.storage.confirm_booking(booking_id, now_local(self.config.timezone))
        except ValueError as exc:
            self._safe_answer(callback_id, str(exc))
            return

        slot = self.storage.get_slot(booking.slot_id)
        self._safe_answer(callback_id, "Запись подтверждена.")
        self._safe_edit(
            chat_id,
            message_id,
            self._master_booking_request_text(booking, slot) + "\n\nСтатус: подтверждено",
            self._back_home_markup(),
        )
        self.api.send_message(
            booking.client_chat_id,
            "Мастер подтвердил запись.\n"
            f"{self._booking_summary_line(booking)}\n"
            f"Контакт: {self.config.studio_contact}",
        )

    def _master_reject_booking(self, callback_id: str, chat_id: int, message_id: int, booking_id: int) -> None:
        if not self.is_master(chat_id):
            self._safe_answer(callback_id, "Только мастер может отклонить запись.")
            return

        try:
            booking = self.storage.reject_booking(booking_id, now_local(self.config.timezone))
        except ValueError as exc:
            self._safe_answer(callback_id, str(exc))
            return

        slot = self.storage.get_slot(booking.slot_id)
        self._safe_answer(callback_id, "Заявка отклонена.")
        self._safe_edit(
            chat_id,
            message_id,
            self._master_booking_request_text(booking, slot) + "\n\nСтатус: отклонено",
            self._back_home_markup(),
        )
        self.api.send_message(
            booking.client_chat_id,
            "К сожалению, мастер не подтвердил это окно.\n"
            "Открой /book и выбери другое время.",
        )

    def _send_my_bookings(self, chat_id: int, message_id: int | None = None) -> None:
        bookings = self.storage.list_client_bookings(chat_id, now_local(self.config.timezone))
        text = self._client_bookings_text(bookings)
        markup = self._client_bookings_markup(bookings)
        if message_id is None:
            self.api.send_message(chat_id, text, reply_markup=markup)
        else:
            self._safe_edit(chat_id, message_id, text, markup)

    def _send_master_help(self, chat_id: int) -> None:
        if not self.is_master(chat_id):
            self.api.send_message(
                chat_id,
                "Этот раздел доступен только мастеру.\n"
                "Используй /whoami, чтобы получить chat id и добавить его в MASTER_CHAT_IDS.",
            )
            return
        self.api.send_message(chat_id, self._master_help_text())

    def _master_add_service(self, chat_id: int, args: str) -> None:
        if not self.is_master(chat_id):
            self.api.send_message(chat_id, "Команда доступна только мастеру.")
            return

        parts = [part.strip() for part in args.split("|")]
        if len(parts) < 3:
            self.api.send_message(
                chat_id,
                "Использование:\n/service_add Название | 90 | 3500 ₽ | Краткое описание",
            )
            return

        name = parts[0]
        try:
            duration = int(parts[1])
        except ValueError:
            self.api.send_message(chat_id, "Длительность должна быть целым числом минут.")
            return

        price = parts[2]
        description = parts[3] if len(parts) > 3 else ""
        service = self.storage.add_service(name, duration, price, description)
        self.api.send_message(chat_id, f"Добавлена услуга #{service.id}: {service.name}")

    def _master_toggle_service(self, chat_id: int, args: str, active: bool) -> None:
        if not self.is_master(chat_id):
            self.api.send_message(chat_id, "Команда доступна только мастеру.")
            return

        try:
            service_id = int(args.strip())
            service = self.storage.set_service_active(service_id, active)
        except ValueError as exc:
            self.api.send_message(chat_id, str(exc))
            return

        action = "включена" if active else "скрыта"
        self.api.send_message(chat_id, f"Услуга «{service.name}» {action}.")

    def _master_add_slot(self, chat_id: int, args: str) -> None:
        if not self.is_master(chat_id):
            self.api.send_message(chat_id, "Команда доступна только мастеру.")
            return

        parts = [part.strip() for part in args.split("|")]
        if len(parts) < 2:
            self.api.send_message(
                chat_id,
                "Использование:\n/slot_add 2026-05-03 14:00 | 90 | Окно для записи",
            )
            return

        start_at = parse_local_datetime(parts[0], self.config.timezone)
        if start_at is None:
            self.api.send_message(chat_id, "Не удалось распознать дату. Используй YYYY-MM-DD HH:MM или DD.MM.YYYY HH:MM.")
            return

        try:
            duration = int(parts[1])
        except ValueError:
            self.api.send_message(chat_id, "Длительность должна быть числом минут.")
            return

        note = parts[2] if len(parts) > 2 else ""
        try:
            slot = self.storage.add_slot(start_at, duration, note)
        except ValueError as exc:
            self.api.send_message(chat_id, str(exc))
            return

        self.api.send_message(
            chat_id,
            f"Добавлено окно #{slot.id}: {format_datetime(slot.start_at, self.config.timezone)}",
        )

    def _master_add_bulk_slots(self, chat_id: int, args: str) -> None:
        if not self.is_master(chat_id):
            self.api.send_message(chat_id, "Команда доступна только мастеру.")
            return

        parts = [part.strip() for part in args.split("|")]
        if len(parts) < 3:
            self.api.send_message(
                chat_id,
                "Использование:\n/slot_bulk 2026-05-03 | 10:00,12:00,14:30 | 90 | Субботние окна",
            )
            return

        base_date = parse_local_date(parts[0], self.config.timezone)
        if base_date is None:
            self.api.send_message(chat_id, "Не удалось распознать дату. Используй YYYY-MM-DD или DD.MM.YYYY.")
            return

        try:
            duration = int(parts[2])
        except ValueError:
            self.api.send_message(chat_id, "Длительность должна быть числом минут.")
            return

        note = parts[3] if len(parts) > 3 else ""
        starts: list[datetime] = []
        for time_part in parts[1].split(","):
            value = f"{base_date.strftime('%Y-%m-%d')} {time_part.strip()}"
            start_at = parse_local_datetime(value, self.config.timezone)
            if start_at is None:
                self.api.send_message(chat_id, f"Не удалось распознать время: {time_part.strip()}")
                return
            starts.append(start_at)

        try:
            created = self.storage.add_bulk_slots(starts, duration, note)
        except ValueError as exc:
            self.api.send_message(chat_id, str(exc))
            return

        self.api.send_message(chat_id, f"Добавлено {len(created)} окон.")

    def _master_list_slots(self, chat_id: int) -> None:
        if not self.is_master(chat_id):
            self.api.send_message(chat_id, "Команда доступна только мастеру.")
            return

        slots = self.storage.list_slots(now_local(self.config.timezone), limit=30)
        if not slots:
            self.api.send_message(chat_id, "Ближайших окон пока нет.")
            return

        lines = ["Ближайшие окна"]
        for slot in slots:
            status = {"open": "свободно", "held": "ожидает", "booked": "занято"}.get(slot.status, slot.status)
            lines.append(
                f"#{slot.id} · {format_datetime(slot.start_at, self.config.timezone)} · {status}"
            )
        self.api.send_message(chat_id, "\n".join(lines))

    def _master_list_pending(self, chat_id: int) -> None:
        if not self.is_master(chat_id):
            self.api.send_message(chat_id, "Команда доступна только мастеру.")
            return

        bookings = self.storage.list_pending_bookings()
        if not bookings:
            self.api.send_message(chat_id, "Новых заявок на подтверждение нет.")
            return

        self.api.send_message(chat_id, f"Ожидают подтверждения: {len(bookings)}")
        for booking in bookings:
            slot = self.storage.get_slot(booking.slot_id)
            self.api.send_message(
                chat_id,
                self._master_booking_request_text(booking, slot),
                reply_markup=self._master_decision_markup(booking.id),
            )

    def _master_schedule(self, chat_id: int, args: str) -> None:
        if not self.is_master(chat_id):
            self.api.send_message(chat_id, "Команда доступна только мастеру.")
            return

        if args:
            schedule_date = parse_local_date(args, self.config.timezone)
        else:
            schedule_date = now_local(self.config.timezone)
        if schedule_date is None:
            self.api.send_message(chat_id, "Не удалось распознать дату. Используй YYYY-MM-DD или DD.MM.YYYY.")
            return

        day_value = date_key(schedule_date, self.config.timezone)
        bookings = self.storage.list_schedule_for_day(day_value, self.config.timezone)
        if not bookings:
            self.api.send_message(chat_id, "На этот день записей пока нет.")
            return

        lines = [f"Расписание на {schedule_date.strftime('%d.%m.%Y')}"]
        for booking in bookings:
            slot = self.storage.get_slot(booking.slot_id)
            status = {"pending": "ожидает", "confirmed": "подтверждено"}.get(booking.status, booking.status)
            lines.append(
                f"{format_time(slot.start_at, self.config.timezone)} · {booking.service_name} · {booking.client_name} · {status}"
            )
        self.api.send_message(chat_id, "\n".join(lines))

    def _welcome_text(self, chat_id: int) -> str:
        base = (
            f"{self.config.studio_name}\n"
            "Бот для записи к мастеру красоты.\n\n"
            "Здесь можно выбрать услугу, посмотреть свободное время и отправить заявку на запись."
        )
        if self.is_master(chat_id):
            base += "\n\nТы вошёл как мастер. Открой /master для команд управления."
        return base

    def _services_text(self) -> str:
        services = self.storage.list_services(active_only=True)
        if not services:
            return "Пока нет опубликованных услуг."

        lines = ["Услуги"]
        for service in services:
            lines.append(
                f"#{service.id} · {service.name}\n"
                f"{service.duration_minutes} мин · {service.price}\n"
                f"{service.description or 'Без дополнительного описания.'}"
            )
        return "\n\n".join(lines)

    def _profile_text(self) -> str:
        return (
            f"{self.config.studio_name}\n"
            f"Контакт: {self.config.studio_contact}\n"
            f"Адрес: {self.config.studio_address}\n\n"
            "Как это работает:\n"
            "1. Клиент выбирает услугу и свободное окно.\n"
            "2. Бот отправляет заявку мастеру.\n"
            "3. Мастер подтверждает или отклоняет запись.\n\n"
            f"Правило отмены: {self.config.studio_policy}"
        )

    def _client_bookings_text(self, bookings: list[Booking]) -> str:
        if not bookings:
            return "У тебя пока нет активных записей."

        lines = ["Мои записи"]
        for booking in bookings:
            slot = self.storage.get_slot(booking.slot_id)
            if slot is None:
                continue
            status = {
                "pending": "ожидает подтверждения",
                "confirmed": "подтверждено",
                "rejected": "отклонено",
                "cancelled": "отменено",
            }.get(booking.status, booking.status)
            lines.append(
                f"#{booking.id} · {booking.service_name}\n"
                f"{format_datetime(slot.start_at, self.config.timezone)}\n"
                f"Статус: {status}"
            )
        return "\n\n".join(lines)

    def _booking_summary_line(self, booking: Booking) -> str:
        slot = self.storage.get_slot(booking.slot_id)
        return f"{booking.service_name} · {format_datetime(slot.start_at, self.config.timezone)}"

    def _master_booking_request_text(self, booking: Booking, slot: Slot | None) -> str:
        client_line = booking.client_name
        if booking.client_username:
            client_line += f" (@{booking.client_username})"

        text = (
            "Новая заявка на запись\n\n"
            f"Клиент: {client_line}\n"
            f"Услуга: {booking.service_name}\n"
            f"Стоимость: {booking.service_price}\n"
            f"Когда: {format_datetime(slot.start_at, self.config.timezone) if slot else 'неизвестно'}"
        )
        if booking.customer_note:
            text += f"\nКомментарий клиента: {booking.customer_note}"
        return text

    def _whoami_text(self, chat_id: int) -> str:
        role = "мастер" if self.is_master(chat_id) else "клиент"
        return f"chat_id: {chat_id}\nРоль: {role}"

    def _master_help_text(self) -> str:
        services = self.storage.list_services(active_only=None)
        services_block = "Услуг пока нет." if not services else "\n".join(
            [
                f"#{service.id} · {service.name} · {service.duration_minutes} мин · {service.price} · {'активна' if service.active else 'скрыта'}"
                for service in services
            ]
        )
        return (
            "Команды мастера\n\n"
            "/service_add Название | 90 | 3500 ₽ | Описание\n"
            "/service_on 2\n"
            "/service_off 2\n"
            "/slot_add 2026-05-03 14:00 | 90 | Окно\n"
            "/slot_bulk 2026-05-03 | 10:00,12:00,14:30 | 90 | Субботние окна\n"
            "/slots\n"
            "/pending\n"
            "/schedule 2026-05-03\n\n"
            "Текущие услуги:\n"
            f"{services_block}"
        )

    def _main_menu_markup(self) -> dict:
        return {
            "inline_keyboard": [
                [
                    {"text": "Записаться", "callback_data": "menu:book"},
                    {"text": "Мои записи", "callback_data": "menu:my"},
                ],
                [
                    {"text": "Услуги", "callback_data": "menu:services"},
                    {"text": "Профиль", "callback_data": "menu:profile"},
                ],
            ]
        }

    def _back_home_markup(self) -> dict:
        return {"inline_keyboard": [[{"text": "Главное меню", "callback_data": "menu:home"}]]}

    def _after_booking_markup(self) -> dict:
        return {
            "inline_keyboard": [
                [
                    {"text": "Мои записи", "callback_data": "menu:my"},
                    {"text": "Главное меню", "callback_data": "menu:home"},
                ]
            ]
        }

    def _back_to_services_markup(self) -> dict:
        return {
            "inline_keyboard": [
                [{"text": "К услугам", "callback_data": "menu:services"}],
                [{"text": "Главное меню", "callback_data": "menu:home"}],
            ]
        }

    def _services_markup(self) -> dict:
        return {
            "inline_keyboard": [
                [{"text": "Выбрать время", "callback_data": "menu:book"}],
                [{"text": "Главное меню", "callback_data": "menu:home"}],
            ]
        }

    def _service_picker_markup(self, services: list[Service]) -> dict:
        rows = [[{"text": f"{service.name} · {service.price}", "callback_data": f"svc:{service.id}"}] for service in services]
        rows.append([{"text": "Главное меню", "callback_data": "menu:home"}])
        return {"inline_keyboard": rows}

    def _days_markup(self, service_id: int, days: list[str]) -> dict:
        rows: list[list[dict]] = []
        current_row: list[dict] = []
        for day_value in days:
            year = int(day_value[0:4])
            month = int(day_value[4:6])
            day = int(day_value[6:8])
            dt = datetime(year, month, day, tzinfo=now_local(self.config.timezone).tzinfo)
            current_row.append(
                {"text": format_day_label(dt, self.config.timezone), "callback_data": f"day:{service_id}:{day_value}"}
            )
            if len(current_row) == 2:
                rows.append(current_row)
                current_row = []
        if current_row:
            rows.append(current_row)
        rows.append([{"text": "К услугам", "callback_data": "menu:services"}])
        return {"inline_keyboard": rows}

    def _slots_markup(self, service_id: int, slots: list[Slot]) -> dict:
        rows: list[list[dict]] = []
        current_row: list[dict] = []
        for slot in slots[:12]:
            label = format_time(slot.start_at, self.config.timezone)
            current_row.append({"text": label, "callback_data": f"slot:{service_id}:{slot.id}"})
            if len(current_row) == 3:
                rows.append(current_row)
                current_row = []
        if current_row:
            rows.append(current_row)
        rows.append([{"text": "К услугам", "callback_data": "menu:services"}])
        return {"inline_keyboard": rows}

    def _slot_preview_markup(self, service_id: int, slot_id: int, slot: Slot) -> dict:
        return {
            "inline_keyboard": [
                [{"text": "Отправить заявку", "callback_data": f"book:{service_id}:{slot_id}"}],
                [{"text": "Назад ко времени", "callback_data": f"day:{service_id}:{date_key(slot.start_at, self.config.timezone)}"}],
            ]
        }

    def _master_decision_markup(self, booking_id: int) -> dict:
        return {
            "inline_keyboard": [
                [
                    {"text": "Подтвердить", "callback_data": f"mc:{booking_id}"},
                    {"text": "Отклонить", "callback_data": f"mr:{booking_id}"},
                ]
            ]
        }

    def _client_bookings_markup(self, bookings: list[Booking]) -> dict:
        rows: list[list[dict]] = []
        for booking in bookings:
            if booking.status not in {"pending", "confirmed"}:
                continue
            rows.append([{"text": f"Отменить #{booking.id}", "callback_data": f"bc:{booking.id}"}])
        rows.append([{"text": "Главное меню", "callback_data": "menu:home"}])
        return {"inline_keyboard": rows}

    def _display_name(self, user: dict) -> str:
        full_name = " ".join(part for part in [user.get("first_name", ""), user.get("last_name", "")] if part).strip()
        return full_name or user.get("username", "Клиент")

    def _safe_edit(self, chat_id: int, message_id: int, text: str, reply_markup: dict | None = None) -> None:
        try:
            self.api.edit_message_text(chat_id, message_id, text, reply_markup=reply_markup)
        except TelegramAPIError as exc:
            if "message is not modified" in str(exc).lower():
                return
            raise

    def _safe_answer(self, callback_query_id: str, text: str = "") -> None:
        try:
            self.api.answer_callback_query(callback_query_id, text)
        except TelegramAPIError:
            return
