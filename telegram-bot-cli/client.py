#!/usr/bin/env python3
"""
Telegram Live Bot Chat CLI (Termux · Kali Linux · Windows · macOS)
------------------------------------------------------------------
Built-in bots (select 1 or 2 right after login):
  [1] @enable_proud_33_bot
  [2] @Onishfhbot

On first launch, asks step-by-step for:
  1. Telegram API_ID (from https://my.telegram.org)
  2. Telegram API_HASH (from https://my.telegram.org)
  3. One-time Phone Number + Telegram OTP login

After login, type 1 or 2 to pick your bot, then send ANY command or random
text message from your Telegram account and read replies LIVE in terminal.
"""

from __future__ import annotations

import argparse
import asyncio
import datetime
import getpass
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

# Prevent Windows CMD cp1252 crashes on Telegram emojis / Hindi / Unicode replies
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from dotenv import load_dotenv
from telethon import TelegramClient, events
from telethon.errors import (
    ApiIdInvalidError,
    FloodWaitError,
    PasswordHashInvalidError,
    PhoneCodeExpiredError,
    PhoneCodeInvalidError,
    PhoneNumberInvalidError,
    RPCError,
    SessionPasswordNeededError,
)

BASE_DIR = Path(__file__).resolve().parent
ENV_FILE = BASE_DIR / ".env"
COMMANDS_FILE = BASE_DIR / "commands.json"
HISTORY_LOG = BASE_DIR / "history.log"

DEFAULT_BOT_1 = "@enable_proud_33_bot"
DEFAULT_BOT_2 = "@Onishfhbot"
DEFAULT_SESSION_NAME = "telegram_user"
DEFAULT_COUNTRY_CODE = "+91"


def parse_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def normalize_phone(raw: str) -> str:
    cleaned = re.sub(r"[\s\-()]", "", raw.strip())
    if not cleaned:
        return ""
    if cleaned.startswith("00"):
        cleaned = "+" + cleaned[2:]
    elif not cleaned.startswith("+"):
        if cleaned.startswith("0") and len(cleaned) == 11:
            cleaned = DEFAULT_COUNTRY_CODE + cleaned[1:]
        elif len(cleaned) == 10 and cleaned.isdigit():
            cleaned = DEFAULT_COUNTRY_CODE + cleaned
        elif cleaned.isdigit():
            cleaned = "+" + cleaned
    return cleaned


def save_env_file(api_id: str, api_hash: str) -> None:
    content = (
        f"TELEGRAM_API_ID={api_id}\n"
        f"TELEGRAM_API_HASH={api_hash}\n"
        f"TARGET_BOT_USERNAME={DEFAULT_BOT_1}\n"
        f"SECONDARY_BOT_USERNAME={DEFAULT_BOT_2}\n"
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


def prompt_for_api_keys() -> tuple[int, str, list[str], str]:
    print("==================================================")
    print("  First-Time Setup")
    print(f"  Built-in Bots: [1] {DEFAULT_BOT_1}  |  [2] {DEFAULT_BOT_2}")
    print("  Get API_ID & API_HASH at: https://my.telegram.org")
    print("==================================================\n")

    while True:
        api_id_raw = input("Step 1/2 - Enter your Telegram API_ID (numbers only): ").strip()
        if api_id_raw.isdigit() and 4 <= len(api_id_raw) <= 12:
            break
        print("  Invalid API_ID. Enter only digits from my.telegram.org.\n")

    while True:
        api_hash = input("Step 2/2 - Paste your Telegram API_HASH: ").strip()
        if re.fullmatch(r"[a-fA-F0-9]{16,64}", api_hash):
            break
        print("  Invalid API_HASH. Copy the exact 32-character hex api_hash from my.telegram.org (no spaces).\n")

    save_env_file(api_id_raw, api_hash)
    print("\nSaved .env locally! Next: verify Telegram account, then pick Bot [1] or [2].\n")
    return int(api_id_raw), api_hash, [DEFAULT_BOT_1, DEFAULT_BOT_2], DEFAULT_SESSION_NAME


def ensure_credentials() -> tuple[int, str, list[str], str]:
    load_dotenv(ENV_FILE, override=True)
    api_id_raw = os.getenv("TELEGRAM_API_ID", "").strip()
    api_hash = os.getenv("TELEGRAM_API_HASH", "").strip()
    bot1 = os.getenv("TARGET_BOT_USERNAME", DEFAULT_BOT_1).strip() or DEFAULT_BOT_1
    bot2 = os.getenv("SECONDARY_BOT_USERNAME", DEFAULT_BOT_2).strip() or DEFAULT_BOT_2
    session_name = os.getenv("SESSION_NAME", DEFAULT_SESSION_NAME).strip() or DEFAULT_SESSION_NAME

    if not api_id_raw.isdigit() or not re.fullmatch(r"[a-fA-F0-9]{16,64}", api_hash):
        return prompt_for_api_keys()

    bots = []
    for b in (bot1, bot2):
        bots.append(b if b.startswith("@") else f"@{b}")

    return int(api_id_raw), api_hash, bots, session_name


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


def safe_print(text: str, end: str = "\n", flush: bool = False) -> None:
    try:
        print(text, end=end, flush=flush)
    except UnicodeEncodeError:
        encoded = text.encode("ascii", errors="replace").decode("ascii")
        print(encoded, end=end, flush=flush)


def render_bot_message(target: str, msg: Any, max_lines: int, edited: bool = False) -> list[Any]:
    text = msg.raw_text or "(media / file reply)"
    tag = "UPDATED REPLY" if edited else "REPLY"
    ts = datetime.datetime.now().strftime("%H:%M:%S")
    safe_print(f"\n[{ts}] {tag} from {target}:")
    safe_print("--------------------------------------------------")
    safe_print(clip_reply(text, max_lines))
    buttons = extract_buttons(msg)
    if buttons:
        safe_print("--------------------------------------------------")
        safe_print("Buttons (type '!click <number>' to press):")
        for idx, btn in enumerate(buttons, start=1):
            safe_print(f"  [{idx}] {getattr(btn, 'text', str(btn))}")
    safe_print("--------------------------------------------------", flush=True)
    return buttons


async def connect_and_authorize() -> tuple[TelegramClient, Any, list[str]]:
    while True:
        api_id, api_hash, bot_list, session_name = ensure_credentials()
        client = TelegramClient(str(BASE_DIR / session_name), api_id, api_hash)

        try:
            await client.connect()
        except Exception as exc:
            safe_print(f"Network/Connection error connecting to Telegram: {exc}")
            safe_print("Check your internet connection (or disable VPN/proxy) and retry.")
            sys.exit(1)

        if await client.is_user_authorized():
            me = await client.get_me()
            return client, me, bot_list

        safe_print("--------------------------------------------------")
        safe_print("  One-Time Telegram Account Verification")
        safe_print("  Enter your Telegram phone number + OTP once.")
        safe_print("  Session saves locally — you will NOT be asked again.")
        safe_print("--------------------------------------------------\n")

        restart_keys = False
        while True:
            raw_phone = input(
                f"Enter your Telegram phone number (example {DEFAULT_COUNTRY_CODE}9876543210): "
            )
            phone = normalize_phone(raw_phone)
            if not phone or len(phone) < 10:
                safe_print("  Invalid phone format. Include country code, e.g. +919876543210\n")
                continue

            safe_print(f"  Sending login code to {phone} ...")
            try:
                sent_code = await client.send_code_request(phone)
                break
            except ApiIdInvalidError:
                safe_print("\nERROR: Telegram rejected your API_ID / API_HASH (ApiIdInvalidError).")
                safe_print("Clearing .env so you can re-enter the exact API_ID and API_HASH from my.telegram.org.\n")
                await client.disconnect()
                try:
                    ENV_FILE.unlink(missing_ok=True)
                except OSError:
                    pass
                restart_keys = True
                break
            except PhoneNumberInvalidError:
                safe_print(f"  ERROR: '{phone}' is not recognized by Telegram. Check digits & country code (e.g. +91...).\n")
            except FloodWaitError as exc:
                safe_print(f"  ERROR: Telegram rate-limited login attempts. Wait {exc.seconds} seconds and try again.\n")
                await client.disconnect()
                sys.exit(1)
            except RPCError as exc:
                safe_print(f"  Telegram error while sending code: {exc}\n")

        if restart_keys:
            continue

        safe_print("  Code sent! Open your Telegram app (chat from 'Telegram') to read the 5-digit code.\n")

        while True:
            code = re.sub(r"\s+", "", input("Enter the 5-digit OTP code from Telegram: ").strip())
            if not code:
                continue
            try:
                await client.sign_in(phone=phone, code=code, phone_code_hash=sent_code.phone_code_hash)
                break
            except PhoneCodeInvalidError:
                safe_print("  Wrong OTP code. Check Telegram app and try again.\n")
            except PhoneCodeExpiredError:
                safe_print("  OTP expired. Restarting login to request a fresh code...\n")
                await client.disconnect()
                restart_keys = True
                break
            except SessionPasswordNeededError:
                safe_print("\n  Two-Step Verification (Cloud Password) is enabled on your Telegram account.")
                while True:
                    pw = getpass.getpass("  Enter your Telegram 2FA password (hidden): ")
                    try:
                        await client.sign_in(password=pw)
                        break
                    except PasswordHashInvalidError:
                        safe_print("  Wrong 2FA password. Try again.\n")
                break
            except RPCError as exc:
                safe_print(f"  Login error: {exc}\n")

        if restart_keys:
            continue

        me = await client.get_me()
        return client, me, bot_list


async def choose_bot_menu(bot_list: list[str]) -> str:
    safe_print("\n==================================================")
    safe_print("  Select Bot to Send Commands:")
    for idx, bot_name in enumerate(bot_list, start=1):
        safe_print(f"    [{idx}] {bot_name}")
    safe_print("==================================================")

    while True:
        choice = (await asyncio.to_thread(input, f"Enter 1 or 2 (1-{len(bot_list)}): ")).strip()
        if choice.isdigit():
            num = int(choice)
            if 1 <= num <= len(bot_list):
                return bot_list[num - 1]
        if choice.startswith("@") and len(choice) > 4:
            return choice
        safe_print(f"  Please type 1 for {bot_list[0]} or 2 for {bot_list[1]}.")


async def run_live_chat(target_override: str | None = None, bot_index: int | None = None) -> None:
    client, me, bot_list = await connect_and_authorize()

    safe_print("\n==================================================")
    safe_print(f"  Telegram Login Connected! User: {me.first_name or ''} (ID: {me.id})")
    safe_print("==================================================")

    if target_override:
        target = target_override if target_override.startswith("@") else f"@{target_override}"
    elif bot_index and 1 <= bot_index <= len(bot_list):
        target = bot_list[bot_index - 1]
    else:
        target = await choose_bot_menu(bot_list)

    cooldown = max(0.5, float(os.getenv("COOLDOWN_SEC", "1")))
    max_lines = int(os.getenv("MAX_REPLY_LINES", "100"))
    save_log = parse_bool(
        os.getenv("SAVE_TRANSCRIPT_LOG"), True
    )

    try:
        entity = await client.get_entity(target)
    except Exception as exc:
        safe_print(f"Error: Could not find Telegram bot {target}: {exc}")
        await client.disconnect()
        sys.exit(1)

    state: dict[str, Any] = {
        "target": target,
        "entity": entity,
        "last_msg": None,
        "last_buttons": [],
        "seen_ids": set(),
    }

    prompt_str = lambda: f"you -> {state['target']}> "

    def handle_incoming(msg: Any, edited: bool = False) -> None:
        if not edited and msg.id in state["seen_ids"]:
            return
        state["seen_ids"].add(msg.id)
        log_history("EDIT" if edited else "RECV", state["target"], msg.raw_text or "(media)", save_log)
        state["last_msg"] = msg
        state["last_buttons"] = render_bot_message(
            state["target"], msg, max_lines, edited=edited
        )

    @client.on(events.NewMessage(incoming=True))
    async def on_new_message(event: Any) -> None:
        try:
            bot_id = state["entity"].id
            if event.chat_id != bot_id and event.sender_id != bot_id:
                return
            handle_incoming(event.message, edited=False)
            safe_print(prompt_str(), end="", flush=True)
        except Exception as exc:
            safe_print(f"\n[Notice] Could not display reply: {exc}", flush=True)

    @client.on(events.MessageEdited(incoming=True))
    async def on_edited_message(event: Any) -> None:
        try:
            bot_id = state["entity"].id
            if event.chat_id != bot_id and event.sender_id != bot_id:
                return
            handle_incoming(event.message, edited=True)
            safe_print(prompt_str(), end="", flush=True)
        except Exception as exc:
            safe_print(f"\n[Notice] Could not display edited reply: {exc}", flush=True)

    # Sync dialogs once so Telethon starts receiving live updates immediately
    try:
        await client.get_dialogs(limit=5)
    except Exception:
        pass

    safe_print("\n--------------------------------------------------")
    safe_print(f"  Active Bot : {state['target']} (Bot ID: {entity.id})")
    safe_print("--------------------------------------------------")
    safe_print("Tip: Send /start first if this is your first chat with this bot.")
    safe_print("Type ANY command or random text message and press Enter.")
    safe_print("Helpers: '!switch' change bot (1/2) | '!click <n>' button | '!history' | '!reset' | 'exit'\n")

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

            if msg_text == "!reset":
                safe_print("Clearing saved .env and session files...")
                await client.disconnect()
                for f in BASE_DIR.glob("*.session*"):
                    try:
                        f.unlink()
                    except OSError:
                        pass
                try:
                    ENV_FILE.unlink(missing_ok=True)
                except OSError:
                    pass
                safe_print("Reset complete. Restart start.bat / start.sh to login again.")
                return

            if msg_text == "!history":
                recent = await client.get_messages(state["entity"], limit=5)
                if not recent:
                    safe_print("  (No messages in this chat yet)")
                for item in reversed(recent):
                    who = "YOU" if item.out else state["target"]
                    safe_print(f"  [{who}] {item.raw_text or '(media)'}")
                continue

            if msg_text.startswith("!click "):
                idx_raw = msg_text.split(None, 1)[1].strip()
                buttons = state["last_buttons"]
                last_msg = state["last_msg"]
                if not last_msg or not buttons:
                    safe_print("No inline buttons on the last bot reply.")
                    continue
                if not idx_raw.isdigit() or not (1 <= int(idx_raw) <= len(buttons)):
                    safe_print(f"Enter a number between 1 and {len(buttons)}.")
                    continue
                idx = int(idx_raw) - 1
                try:
                    await last_msg.click(idx)
                    safe_print(f"-> Pressed button [{idx_raw}] ({getattr(buttons[idx], 'text', '')})")
                except Exception as exc:
                    safe_print(f"Button click failed: {exc}")
                continue

            if msg_text.lower() in {"!switch", "!bot", "!menu"}:
                chosen = await choose_bot_menu(bot_list)
                try:
                    new_entity = await client.get_entity(chosen)
                    state["target"] = chosen
                    state["entity"] = new_entity
                    state["last_msg"] = None
                    state["last_buttons"] = []
                    state["seen_ids"] = set()
                    safe_print(f"\nSwitched active bot to {chosen} (Bot ID: {new_entity.id})\n")
                except Exception as exc:
                    safe_print(f"Could not switch to {chosen}: {exc}")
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
                        state["seen_ids"] = set()
                        safe_print(f"Switched live chat to {new_t}")
                    except Exception as exc:
                        safe_print(f"Could not switch to {new_t}: {exc}")
                continue

            try:
                sent = await client.send_message(state["entity"], msg_text)
                log_history("SENT", state["target"], msg_text, save_log)
                safe_print(f"  [Sent to {state['target']} · msg #{sent.id}] waiting for reply...", flush=True)

                # Actively poll briefly as a fallback in case push updates are delayed
                got_reply = False
                for _ in range(8):
                    await asyncio.sleep(0.5)
                    recent_msgs = await client.get_messages(state["entity"], min_id=sent.id, limit=5)
                    incoming_new = [m for m in reversed(recent_msgs) if not m.out and m.id not in state["seen_ids"]]
                    if incoming_new:
                        for reply_msg in incoming_new:
                            handle_incoming(reply_msg, edited=False)
                        got_reply = True
                        break
                    if any(m.id in state["seen_ids"] for m in recent_msgs if not m.out):
                        got_reply = True
                        break

                if not got_reply:
                    safe_print(f"  (Message delivered to {state['target']}. Still listening — if the bot replies later it will appear here.)")

                await asyncio.sleep(cooldown)
            except FloodWaitError as exc:
                safe_print(f"Telegram FloodWait: waiting {exc.seconds}s...")
                await asyncio.sleep(exc.seconds)
            except RPCError as exc:
                safe_print(f"Telegram error: {exc}")
    finally:
        await client.disconnect()
        safe_print("\nDisconnected cleanly.")


async def run_single_send(
    message: str, target_override: str | None = None, bot_index: int | None = None
) -> None:
    client, _, bot_list = await connect_and_authorize()
    if target_override:
        target = target_override if target_override.startswith("@") else f"@{target_override}"
    elif bot_index and 1 <= bot_index <= len(bot_list):
        target = bot_list[bot_index - 1]
    else:
        target = bot_list[0]

    timeout_sec = float(os.getenv("REPLY_TIMEOUT_SEC", "15"))
    max_lines = int(os.getenv("MAX_REPLY_LINES", "100"))
    save_log = parse_bool(
        os.getenv("SAVE_TRANSCRIPT_LOG"), True
    )

    try:
        entity = await client.get_entity(target)
        sent = await client.send_message(entity, message)
        log_history("SENT", target, message, save_log)
        safe_print(f"-> Sent to {target} (msg #{sent.id}): {message}")

        deadline = asyncio.get_running_loop().time() + timeout_sec
        while asyncio.get_running_loop().time() < deadline:
            await asyncio.sleep(0.5)
            replies = await client.get_messages(entity, min_id=sent.id, limit=5)
            incoming = [m for m in reversed(replies) if not m.out]
            if incoming:
                for reply in incoming:
                    log_history("RECV", target, reply.raw_text or "(media)", save_log)
                    render_bot_message(target, reply, max_lines)
                return
        safe_print(f"(Message delivered to {target}, but no reply arrived within {timeout_sec:.0f}s)")
    finally:
        await client.disconnect()


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="telegram-bot-cli",
        description=f"Live Telegram chat CLI for [1] {DEFAULT_BOT_1} and [2] {DEFAULT_BOT_2}.",
    )
    parser.add_argument(
        "--bot",
        type=int,
        choices=[1, 2],
        default=None,
        help=f"Skip menu and select bot directly: 1={DEFAULT_BOT_1}, 2={DEFAULT_BOT_2}",
    )
    parser.add_argument(
        "--target",
        default=None,
        help="Optional override target bot username",
    )
    sub = parser.add_subparsers(dest="action")

    sub.add_parser("chat", help="Open live real-time chat command panel (default)")
    send_p = sub.add_parser("send", help="Send a single command or message and print reply")
    send_p.add_argument("message", nargs="+", help="Any command or text message")

    args = parser.parse_args()
    if args.action == "send":
        asyncio.run(run_single_send(" ".join(args.message).strip(), args.target, args.bot))
    else:
        asyncio.run(run_live_chat(args.target, args.bot))


if __name__ == "__main__":
    main()
