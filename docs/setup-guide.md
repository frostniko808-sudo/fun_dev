# Setup Guide

## 1. Create the Bot

1. Open `@BotFather` in Telegram.
2. Create a new bot.
3. Copy the token.

## 2. Configure `.env`

Copy `.env.example` to `.env` and fill:

- `TELEGRAM_BOT_TOKEN`
- `STUDIO_NAME`
- `STUDIO_CONTACT`
- `STUDIO_ADDRESS`
- `MASTER_CHAT_IDS`

If you do not know your `chat_id`, start the bot first and run `/whoami`.

## 3. Start the Bot

```powershell
python -m bot
```

## 4. Initial Master Setup

Create services:

```text
/service_add Маникюр + покрытие | 120 | 3500 ₽ | Снятие, выравнивание и покрытие
/service_add Коррекция бровей | 60 | 2000 ₽ | Форма и окрашивание
```

Create free windows:

```text
/slot_add 2026-05-03 12:00 | 120 | Дневное окно
/slot_bulk 2026-05-04 | 10:00,13:00,16:00 | 90 | Воскресные окна
```

Check pending requests:

```text
/pending
```

Check the day schedule:

```text
/schedule 2026-05-03
```

## Tests

```powershell
python -m unittest discover -s tests -v
```

## Storage

All data is stored in `storage/bot_state.json`.
