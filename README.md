# telegram-bot-cli — Live Telegram Bot Chat CLI (@enable_proud_33_bot)

Ready-to-upload GitHub repository that runs on **Termux (Android)**, **Kali Linux**, **macOS**, and **Windows**.

- Target bot is pre-set by default to **`@enable_proud_33_bot`** (setup never asks for a bot username).
- On first start, asks one-by-one for your personal **`API_ID`** and **`API_HASH`** (from https://my.telegram.org) and logs in once with your Phone + Telegram OTP.
- Opens a **real-time chat command panel**: type ANY command or random text message, it goes straight from your Telegram account to `@enable_proud_33_bot`, and every reply streams live into your terminal!

---

## 1. Upload This Folder to GitHub
1. Unzip `telegram-bot-cli.zip` and upload all files inside it to a new GitHub repository (safe to upload — contains zero secrets).

## 2. Clone & Run on Termux (Android)
```bash
pkg update && pkg install -y git python
git clone https://github.com/<your-username>/telegram-bot-cli.git
cd telegram-bot-cli
bash start.sh
```

## 3. Clone & Run on Kali Linux / Ubuntu
```bash
git clone https://github.com/<your-username>/telegram-bot-cli.git
cd telegram-bot-cli
bash start.sh
```

## 4. Clone & Run on Windows (CMD / PowerShell)
```bat
git clone https://github.com/<your-username>/telegram-bot-cli.git
cd telegram-bot-cli
start.bat
```

---

## Live Chat Panel Commands
Once connected (`you -> @enable_proud_33_bot>`), type **anything** and press Enter:
- Any slash command: `/start`, `/help`, `/status`
- Any random text message: `hello`, `12345`, etc.
- `!click 1` — Press inline keyboard button #1 on the bot's latest reply
- `!history` — Show the last 5 messages in chat
- `!target @other_bot` — Optionally switch bot mid-session
- `exit` — Disconnect cleanly

One-shot single command anytime:
- Termux / Kali: `bash cmd.sh /start`
- Windows: `cmd.bat /start`

## Security
- `.gitignore` automatically blocks `.env`, `*.session`, `venv/`, and `history.log` so your private login never gets pushed to GitHub.
