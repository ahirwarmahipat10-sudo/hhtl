# telegram-bot-cli — Live Telegram Dual-Bot Chat CLI

Ready-to-upload GitHub repository that runs on **Termux (Android)**, **Kali Linux**, **macOS**, and **Windows**.

- Built-in Bot Selector after Telegram OTP login:
  - **`[1]` `@enable_proud_33_bot`**
  - **`[2]` `@Onishfhbot`**
- On first start, asks one-by-one for your personal **`API_ID`** and **`API_HASH`** (from https://my.telegram.org), verifies your Telegram account once with Phone + OTP, then shows the **`1 / 2`** bot menu.
- Type **`1`** or **`2`** to pick your bot, then send ANY command or random text message and read every reply live in your terminal!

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
After typing **`1`** or **`2`**, type **anything** and press Enter:
- Any slash command: `/start`, `/help`, `/status`
- Any random text message: `hello`, `12345`, etc.
- `!switch` — Open the `[1] @enable_proud_33_bot / [2] @Onishfhbot` menu anytime to switch bots
- `!click 1` — Press inline keyboard button #1 on the bot's latest reply
- `!history` — Show the last 5 messages in chat
- `!reset` — Clear saved `.env` and session to re-login
- `exit` — Disconnect cleanly

One-shot single command anytime:
- Termux / Kali: `bash cmd.sh /start`
- Windows: `cmd.bat /start`

## Security
- `.gitignore` automatically blocks `.env`, `*.session`, `venv/`, and `history.log` so your private login never gets pushed to GitHub.
