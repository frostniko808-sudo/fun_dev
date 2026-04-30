# OrbitDesk Bot

OrbitDesk Bot is a universal Telegram assistant built on top of the official Telegram Bot API.

It is designed as a portfolio-ready project: modular, dependency-light, easy to run, and useful from day one.

## Why It Feels Different

- Built without heavy bot frameworks.
- Uses the official Bot API over long polling.
- Keeps data in local JSON storage, so it works without a database.
- Combines note capture, reminders, text utilities, focus timers, and interactive menus in one bot.
- Easy to extend with new commands because the command handling is separated from transport and storage.

## Features

- `/start`, `/help`, `/menu`, `/status`
- `/note`, `/notes`, `/clear_notes`
- `/remind 1h30m submit report`
- `/focus 25m finish landing page`
- `/reminders`
- `/tool upper hello world`
- `/tool stats some text here`
- Inline menu with quick navigation
- Natural shortcuts like `note: buy milk`

## Project Structure

- `bot/app.py` - app bootstrap, polling loop, reminder worker
- `bot/handlers.py` - command routing and user-facing behavior
- `bot/storage.py` - JSON persistence for notes and reminders
- `bot/telegram_api.py` - small Telegram Bot API client
- `bot/time_parser.py` - duration parsing like `1h30m`
- `bot/text_tools.py` - text utility commands
- `tests/` - unit tests for parsing and text tools

## Quick Start

1. Create a bot with `@BotFather` and copy the token.
2. Copy `.env.example` to `.env`.
3. Fill in `TELEGRAM_BOT_TOKEN`.
4. Run:

```powershell
python -m bot
```

## Environment

```env
TELEGRAM_BOT_TOKEN=
BOT_NAME=OrbitDesk Bot
BOT_SHORT_DESCRIPTION=Universal helper bot for notes, reminders, focus sessions, and text tools.
BOT_DESCRIPTION=OrbitDesk Bot helps capture notes, schedule reminders, run focus timers, and transform text with a lightweight modular architecture.
BOT_POLL_TIMEOUT=25
BOT_REMINDER_TICK=2
BOT_DATA_PATH=storage/bot_state.json
```

## Commands

### Core

- `/start` - welcome message and onboarding
- `/help` - command reference
- `/menu` - inline navigation menu
- `/status` - notes and reminder counts for the current chat

### Notes

- `/note <text>` - save a note
- `/notes` - list saved notes
- `/clear_notes` - remove all notes for the current chat

### Reminders

- `/remind <duration> <text>` - schedule a reminder
- `/focus <duration> <task>` - schedule a focus timer
- `/reminders` - show pending reminders

### Text Tools

- `/tool upper <text>`
- `/tool lower <text>`
- `/tool title <text>`
- `/tool clean <text>`
- `/tool reverse <text>`
- `/tool slug <text>`
- `/tool stats <text>`

## Example Session

```text
/note Call the designer at 16:00
/remind 45m Call the designer
/focus 25m Ship README rewrite
/tool slug Universal Telegram Assistant
```

## Running Tests

```powershell
python -m unittest discover -s tests -v
```

## Ideas For Next Versions

- recurring reminders
- per-chat preferences
- export notes to markdown
- webhook deployment mode
- admin commands for team chats

## License

MIT
