#!/usr/bin/env python3
"""
Telegram Live Bot Chat CLI (Termux · Kali Linux · Windows · macOS)
------------------------------------------------------------------
Default target bot: @enable_proud_33_bot (no username prompt required).
On first launch, asks step-by-step for:
  1. Telegram API_ID (from https://my.telegram.org)
  2. Telegram API_HASH (from https://my.telegram.org)
  3. One-time Phone Number + Telegram OTP login

After setup, sends ANY command or random text message from your Telegram
account directly to @enable_proud_33_bot and prints every reply LIVE in your terminal.
"""

from __future__ import annotations

import argparse
import asyncio
import datetime
import getpass
import json
import os
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from telethon import TelegramClient, events
from telethon.errors import FloodWaitError, RPCError

BASE_DIR = Path(__file__).resolve().parent
ENV_FILE = BASE_DIR / ".env"
COMMANDS_FILE = BASE_DIR / "commands.json"
HISTORY_LOG = BASE_DIR / "history.log"

DEFAULT_TARGET_BOT = "@enable_proud_33_bot"
DEFAULT_SESSION_NAME = "telegram_user"
DEFAULT_COUNTRY_CODE = "+91"


def parse_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def save_env_file(api_id: str, api_hash: str) -> None:
    content = (
        f"TELEGRAM_API_ID={api_id}\n"
        f"TELEGRAM_API_HASH={api_hash}\n"
        f"TARGET_BOT_USERNAME={DEFAULT_TARGET_BOT}\n"
        f"SESSION_NAME={DEFAULT_SESSION_NAME}\n"
        f"COOLDOWN_SEC=1\n"
        f"MAX_REPLY_LINES=100\n"
        f"SAVE_TRANSCRIPT_LOG=true\n"
    )
    ENV_FILE.write_text(content, encoding="utf-8")
    try:
        os.chmod(ENV_FILE, 0o600)
    except OSError:
        pass


def ensure_credentials() -> tuple[int, str, str, str]:
    load_dotenv(ENV_FILE)
    api_id_raw = os.getenv("TELEGRAM_API_ID", "").strip()
    api_hash = os.getenv("TELEGRAM_API_HASH", "").strip()
    target_bot = os.getenv("TARGET_BOT_USERNAME", DEFAULT_TARGET_BOT).strip() or DEFAULT_TARGET_BOT
    session_name = os.getenv("SESSION_NAME", DEFAULT_SESSION_NAME).strip() or DEFAULT_SESSION_NAME

    if not api_id_raw.isdigit() or not api_hash or "REPLACE_WITH" in api_hash:
        print("==================================================")
        print(f"  First-Time Setup (Target Bot: {DEFAULT_TARGET_BOT})")
        print("  Get API_ID & API_HASH at: https://my.telegram.org")
        print("==================================================\n")

        while True:
            api_id_raw = input("Step 1/2 - Enter your Telegram API_ID (numbers only): ").strip()
            if api_id_raw.isdigit() and 4 <= len(api_id_raw) <= 12:
                break
            print("  Invalid API_ID. Please enter only digits from my.telegram.org.\n")

        while True:
            api_hash = input("Step 2/2 - Paste your Telegram API_HASH: ").strip()
            if len(api_hash) >= 16:
                break
            print("  Invalid API_HASH. Please paste the full hex string from my.telegram.org.\n")

        save_env_file(api_id_raw, api_hash)
        print(f"\nSaved .env locally! Default bot locked to {DEFAULT_TARGET_BOT}.\n")
        target_bot = DEFAULT_TARGET_BOT
        session_name = DEFAULT_SESSION_NAME

    if not target_bot.startswith("@"):
        target_bot = f"@{target_bot}"

    return int(api_id_raw), api_hash, target_bot, session_name


def log_history(direction: str, target: str, text: str, enabled: bool) -> None:
    if not enabled:
        return
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    clean = text.replace("\n", " | ")
    with HISTORY_LOG.open("a", encoding="utf-8") as fh:
        fh.write(f"{ts} [{direction}] {target}: {clean}\n")


def clip_reply(text: str, max_lines: int) -> str:
    lines = text.splitlines()
    if len(lines) <= max_lines:
        return text
    return "\n".join(lines[:max_lines]) + f"\n... [truncated to {max_lines} lines]"


def extract_buttons(msg: Any) -> list[Any]:
    flat: list[Any] = []
    if not getattr(msg, "buttons", None):
        return flat
    for row in msg.buttons:
        for btn in row:
            flat.append(btn)
    return flat


def render_bot_message(target: str, msg: Any, max_lines: int, edited: bool = False) -> list[Any]:
    text = msg.raw_text or "(media / non-text reply)"
    tag = "UPDATED REPLY" if edited else "REPLY"
    ts = datetime.datetime.now().strftime("%H:%M:%S")
    print(f"\n[{ts}] {tag} from {target}:")
    print("--------------------------------------------------")
    print(clip_reply(text, max_lines))
    buttons = extract_buttons(msg)
    if buttons:
        print("--------------------------------------------------")
        print("Buttons (type '!click <number>' to press):")
        for idx, btn in enumerate(buttons, start=1):
            print(f"  [{idx}] {getattr(btn, 'text', str(btn))}")
    print("--------------------------------------------------")
    return buttons


async def ensure_logged_in(client: TelegramClient) -> Any:
    await client.connect()
    if not await client.is_user_authorized():
        print("--------------------------------------------------")
        print("  One-Time Account Verification (Required once by Telegram)")
        print("  API_ID & API_HASH only identify the app — verify your")
        print("  phone + OTP once so messages send from YOUR Telegram ID.")
        print("  Saved locally so you will NOT be asked again.")
        print("--------------------------------------------------\n")
        await client.start(
            phone=lambda: input(
                f"Enter your Telegram phone number (example {DEFAULT_COUNTRY_CODE}9876543210): "
            ).strip(),
            code_callback=lambda: input(
                "Enter the 5-digit OTP sent to your Telegram app: "
            ).strip(),
            password=lambda: getpass.getpass(
                "Enter your Telegram 2FA password (hidden): "
            ),
        )
    me = await client.get_me()
    return me


async def run_live_chat(target_override: str | None = None) -> None:
    api_id, api_hash, default_target, session_name = ensure_credentials()
    target = target_override or default_target
    if not target.startswith("@"):
        target = f"@{target}"

    cooldown = max(0.5, float(os.getenv("COOLDOWN_SEC", "1")))
    max_lines = int(os.getenv("MAX_REPLY_LINES", "100"))
    save_log = parse_bool(
        os.getenv("SAVE_TRANSCRIPT_LOG"), True
    )

    client = TelegramClient(str(BASE_DIR / session_name), api_id, api_hash)
    me = await ensure_logged_in(client)

    try:
        entity = await client.get_entity(target)
    except Exception as exc:
        print(f"Error: Could not find Telegram bot {target}: {exc}", file=sys.stderr)
        await client.disconnect()
        sys.exit(1)

    state: dict[str, Any] = {
        "target": target,
        "entity": entity,
        "last_msg": None,
        "last_buttons": [],
    }

    prompt_str = lambda: f"you -> {state['target']}> "

    @client.on(events.NewMessage(incoming=True))
    async def on_new_message(event: Any) -> None:
        if event.chat_id != state["entity"].id:
            return
        log_history("RECV", state["target"], event.raw_text or "(media)", save_log)
        state["last_msg"] = event.message
        state["last_buttons"] = render_bot_message(
            state["target"], event.message, max_lines, edited=False
        )
        print(prompt_str(), end="", flush=True)

    @client.on(events.MessageEdited(incoming=True))
    async def on_edited_message(event: Any) -> None:
        if event.chat_id != state["entity"].id:
            return
        log_history("EDIT", state["target"], event.raw_text or "(media)", save_log)
        state["last_msg"] = event.message
        state["last_buttons"] = render_bot_message(
            state["target"], event.message, max_lines, edited=True
        )
        print(prompt_str(), end="", flush=True)

    print("\n==================================================")
    print(f"  Setup Successful! Logged in as: {me.first_name or ''} (ID: {me.id})")
    print(f"  Connected Bot : {state['target']}")
    print("==================================================")
    print("Type ANY command or random text message to send to the bot.")
    print("Replies appear automatically right here in your terminal.")
    print("Commands: '!click <n>' press button | '!history' last 5 replies | 'exit' quit\n")

    try:
        while True:
            try:
                user_text = await asyncio.to_thread(input, prompt_str())
            except (EOFError, KeyboardInterrupt):
                break

            msg_text = user_text.strip()
            if not msg_text:
                continue
            if msg_text.lower() in {"exit", "quit"}:
                break

            if msg_text == "!history":
                recent = await client.get_messages(state["entity"], limit=5)
                for item in reversed(recent):
                    who = "YOU" if item.out else state["target"]
                    print(f"  [{who}] {item.raw_text or '(media)'}")
                continue

            if msg_text.startswith("!click "):
                idx_raw = msg_text.split(None, 1)[1].strip()
                buttons = state["last_buttons"]
                last_msg = state["last_msg"]
                if not last_msg or not buttons:
                    print("No inline buttons on the last bot reply.")
                    continue
                if not idx_raw.isdigit() or not (1 <= int(idx_raw) <= len(buttons)):
                    print(f"Enter a number between 1 and {len(buttons)}.")
                    continue
                idx = int(idx_raw) - 1
                try:
                    await last_msg.click(idx)
                    print(f"-> Pressed button [{idx_raw}] ({getattr(buttons[idx], 'text', '')})")
                except Exception as exc:
                    print(f"Button click failed: {exc}", file=sys.stderr)
                continue

            if msg_text.startswith("!target "):
                new_t = msg_text.split(None, 1)[1].strip()
                if new_t:
                    if not new_t.startswith("@"):
                        new_t = f"@{new_t}"
                    try:
                        new_entity = await client.get_entity(new_t)
                        state["target"] = new_t
                        state["entity"] = new_entity
                        state["last_msg"] = None
                        state["last_buttons"] = []
                        print(f"Switched live chat to {new_t}")
                    except Exception as exc:
                        print(f"Could not switch to {new_t}: {exc}")
                continue

            try:
                await client.send_message(state["entity"], msg_text)
                log_history("SENT", state["target"], msg_text, save_log)
                await asyncio.sleep(cooldown)
            except FloodWaitError as exc:
                print(f"Telegram FloodWait: waiting {exc.seconds}s...", file=sys.stderr)
                await asyncio.sleep(exc.seconds)
            except RPCError as exc:
                print(f"Telegram error: {exc}", file=sys.stderr)
    finally:
        await client.disconnect()
        print("\nDisconnected cleanly.")


async def run_single_send(message: str, target_override: str | None = None) -> None:
    api_id, api_hash, default_target, session_name = ensure_credentials()
    target = target_override or default_target
    if not target.startswith("@"):
        target = f"@{target}"

    timeout_sec = float(os.getenv("REPLY_TIMEOUT_SEC", "15"))
    max_lines = int(os.getenv("MAX_REPLY_LINES", "100"))
    save_log = parse_bool(
        os.getenv("SAVE_TRANSCRIPT_LOG"), True
    )

    client = TelegramClient(str(BASE_DIR / session_name), api_id, api_hash)
    await ensure_logged_in(client)

    try:
        async with client.conversation(target, timeout=timeout_sec) as conv:
            await conv.send_message(message)
            log_history("SENT", target, message, save_log)
            print(f"-> Sent to {target}: {message}")
            try:
                reply = await conv.get_response()
                log_history("RECV", target, reply.raw_text or "(media)", save_log)
                render_bot_message(target, reply, max_lines)
            except asyncio.TimeoutError:
                print(f"(No reply from {target} within {timeout_sec:.0f}s)")
    finally:
        await client.disconnect()


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="telegram-bot-cli",
        description=f"Live Telegram chat CLI pre-configured for {DEFAULT_TARGET_BOT}.",
    )
    parser.add_argument(
        "--target",
        default=None,
        help=f"Optional override target bot (default: {DEFAULT_TARGET_BOT})",
    )
    sub = parser.add_subparsers(dest="action")

    sub.add_parser("chat", help="Open live real-time chat command panel (default)")
    send_p = sub.add_parser("send", help="Send a single command or message and print reply")
    send_p.add_argument("message", nargs="+", help="Any command or text message")

    args = parser.parse_args()
    if args.action == "send":
        asyncio.run(run_single_send(" ".join(args.message).strip(), args.target))
    else:
        asyncio.run(run_live_chat(args.target))


if __name__ == "__main__":
    main()
