# Setup Guide

## Local Run

1. Install Python 3.11 or newer.
2. Create your bot in Telegram via `@BotFather`.
3. Copy `.env.example` to `.env`.
4. Put your bot token into `TELEGRAM_BOT_TOKEN`.
5. Start the bot:

```powershell
python -m bot
```

## Tests

```powershell
python -m unittest discover -s tests -v
```

## First Commands To Try

```text
/start
/status
/note Buy coffee beans
/remind 15m Check the build
/focus 25m Finish the feature draft
/tool stats The quick brown fox jumps over the lazy dog
```

## Storage

The bot keeps local data in `storage/bot_state.json`.

This file is created automatically on first run and is ignored by Git.
