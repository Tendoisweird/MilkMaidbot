# Telegram Private-Channel Subscription Bot

## Included features
- 300 Telegram Stars for 30 days.
- Manual renewal requests with owner approval/rejection.
- Day 25 and day 29 expiry reminders.
- Automatic expiry removal (ban then unban, so the member can rejoin later).
- Admin commands: `/admin`, `/stats`, `/subscribers`, `/pending`,
  `/approve USER_ID`, `/reject USER_ID`.

## Required environment variables
- `BOT_TOKEN`: token from BotFather.
- `OWNER_ID`: your numeric Telegram user ID.
- `CHANNEL_ID`: numeric private channel ID, usually beginning with `-100`.
- `DB_PATH`: optional. On Railway with a mounted volume, use `/data/subscriptions.db`.

## Telegram setup
1. Add the bot as an administrator of your private channel.
2. Give it permission to invite users and restrict/ban members.
3. Keep the channel private.
4. Message the bot privately and send `/start` once before testing messages.

## Run locally
```bash
pip install -r requirements.txt
python main.py
```

## Railway deployment
1. Upload this project to a private GitHub repository.
2. Create a Railway project and deploy the repository.
3. Set the start command to `python main.py` (or use the included Procfile).
4. Add `BOT_TOKEN`, `OWNER_ID`, `CHANNEL_ID`.
5. Add a Railway Volume mounted at `/data`, then set `DB_PATH=/data/subscriptions.db`.
6. Deploy and inspect the logs.

A persistent volume is important: without it, the SQLite membership database may be lost when the service is redeployed.

## Important
- This project has been assembled as a compatible baseline, but it still needs to be deployed and tested with your actual bot token, channel ID, and Telegram admin permissions.
- Do not share your bot token with anyone.
- Before accepting real payments, test the full Stars purchase and renewal process with a controlled test account.
- The bot cannot message a user until that user has opened the bot and pressed Start.
