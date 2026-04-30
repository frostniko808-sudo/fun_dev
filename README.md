# StudioFlow Beauty Bot

`StudioFlow Beauty Bot` is a Telegram-native booking assistant for beauty masters.

The bot lets the master publish services, open available time slots, receive booking requests, and confirm or reject each appointment directly inside Telegram.

## What Makes It Strong

- Built specifically for solo beauty masters and small studios.
- Client flow is fast: service -> date -> time -> booking request.
- The master controls availability manually, which avoids accidental double-bookings.
- Every appointment goes through confirmation, so the master stays in control.
- Confirmed appointments get reminder messages.
- No heavy frameworks and no database required for the first launch.

## Product Direction

The feature set was shaped against current leaders in salon booking and service automation:

- Fresha: online booking, reminders, and strong client profile workflows
- Booksy: staff scheduling, calendar-centric management, marketing-first experience
- DIKIDI: specialist choice, online booking, profile, chat, pricing and reviews
- YCLIENTS / Altegio: multi-channel online booking, widgets, messaging flows, automation
- EasyWeek: clean client booking, reminders, staff scheduling, embedded widgets

Official references:

- [Fresha features](https://www.fresha.com/for-business/features)
- [Booksy core features](https://support.booksy.com/hc/en-us/articles/16460372265106-What-are-Booksy-s-Core-Features)
- [DIKIDI online app features](https://support.dikidi.app/en/knowledge-bases/6/articles/612-main-features-of-the-dikidi-online-app)
- [YCLIENTS online booking](https://www.yclients.company/online-booking)
- [Altegio online booking setup](https://support-landing.altegio.cloud/support/en/knowledge-base/4904892003357-setting-online-booking-in-the-mobile-app/)
- [EasyWeek hair salon booking](https://easyweek.io/business/solutions/hair-salon)

## Features

### For clients

- browse services
- view real available dates and time slots
- send a booking request in a few taps
- see booking status
- cancel a pending or confirmed booking
- get reminder messages before the appointment

### For the master

- add services with duration, price, and description
- hide or re-enable services
- add one slot or a batch of slots for a day
- prevent overlapping time windows
- receive booking requests with inline confirm / reject buttons
- view pending requests
- view schedule for a selected day

## Core Flow

1. The master creates services.
2. The master adds free time windows.
3. A client chooses a service.
4. The bot shows available dates and times.
5. The client sends a booking request.
6. The master confirms or rejects the request.
7. The client receives status updates and reminders.

## Project Structure

- `bot/app.py` - polling loop and reminder worker
- `bot/handlers.py` - client and master flows
- `bot/storage.py` - local JSON storage for services, slots, and bookings
- `bot/datetime_tools.py` - timezone-aware datetime parsing and formatting
- `bot/telegram_api.py` - minimal Telegram Bot API client
- `tests/` - booking and datetime tests

## Quick Start

1. Create a bot via `@BotFather`.
2. Copy `.env.example` to `.env`.
3. Fill `TELEGRAM_BOT_TOKEN`.
4. Send any message to your bot and use `/whoami` to get your `chat_id`.
5. Put your `chat_id` into `MASTER_CHAT_IDS`.
6. Run:

```powershell
python -m bot
```

## Environment

```env
TELEGRAM_BOT_TOKEN=
BOT_NAME=StudioFlow Beauty Bot
STUDIO_NAME=StudioFlow Beauty
BOT_TIMEZONE=Europe/Moscow
MASTER_CHAT_IDS=123456789
STUDIO_ADDRESS=Москва, ул. Пример, 12
STUDIO_CONTACT=@studioflow_master
STUDIO_POLICY=Отмена записи желательна минимум за 12 часов до визита.
BOT_POLL_TIMEOUT=25
BOT_REMINDER_TICK=60
BOT_DATA_PATH=storage/bot_state.json
```

## Main Commands

### Client

- `/start`
- `/book`
- `/services`
- `/my`
- `/profile`

### Master

- `/whoami`
- `/master`
- `/service_add Название | 90 | 3500 ₽ | Описание`
- `/service_on 2`
- `/service_off 2`
- `/slot_add 2026-05-03 14:00 | 90 | Окно`
- `/slot_bulk 2026-05-03 | 10:00,12:00,14:30 | 90 | Субботние окна`
- `/slots`
- `/pending`
- `/schedule 2026-05-03`

## Running Tests

```powershell
python -m unittest discover -s tests -v
```

## Good Next Steps

- deposits / prepayments
- blackout dates and vacation mode
- waitlist for busy slots
- recurring working templates
- multiple masters in one bot
- admin analytics and repeat-visit insights

## License

MIT
