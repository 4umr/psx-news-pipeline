"""Telegram delivery (Bot API). Falls back to printing when no token is set."""
from __future__ import annotations

import html
import os
import re
import sys
import time

from .common import ROOT, http, log
from .style import tidy

MAX_LEN = 4000  # Telegram limit is 4096


def _vis(text: str) -> int:
    """Length Telegram counts: tags and link URLs are not part of the limit."""
    return len(html.unescape(re.sub(r"<[^>]+>", "", text)))


def clip(text: str, limit: int = 1000) -> str:
    """A caption short enough for Telegram, without breaking its formatting. The limit counts VISIBLE characters;
    cutting the raw text at 1,000 could end inside a tag ('<i>Views bel'), and Telegram then refuses the whole
    album (25 Dec 2026 08:30, the morning cards). Whole lines are dropped from the end; tags left open are closed."""
    if _vis(text) <= limit:
        return text
    lines = text.split("\n")
    while len(lines) > 1 and _vis("\n".join(lines)) > limit:
        lines.pop()
    out = "\n".join(lines).rstrip()
    if _vis(out) > limit:  # one very long line: plain text, cut at a word
        plain = html.unescape(re.sub(r"<[^>]+>", "", out))[:limit - 3].rsplit(" ", 1)[0]
        return html.escape(plain, quote=False) + "..."
    open_tags: list[str] = []
    for close, tag in re.findall(r"<(/?)([a-z]+)[^>]*>", out):
        if not close:
            open_tags.append(tag)
        elif tag in open_tags:
            open_tags.reverse()
            open_tags.remove(tag)
            open_tags.reverse()
    return out + "".join(f"</{t}>" for t in reversed(open_tags))


def _split(text: str) -> list[str]:
    if _vis(text) <= MAX_LEN:
        return [text]
    # Split on blank lines first so a news item / section is never cut in half
    parts, cur = [], ""
    for para in text.split("\n\n"):
        chunks = [para] if _vis(para) < MAX_LEN else para.split("\n")
        for chunk in chunks:
            if cur and _vis(cur) + _vis(chunk) + 2 > MAX_LEN:
                parts.append(cur.rstrip())
                cur = ""
            cur += chunk + ("\n\n" if chunk is para else "\n")
    if cur.strip():
        parts.append(cur.rstrip())
    return parts


class Sender:
    def __init__(self, dry_run: bool = False):
        self.token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
        self.chats = [c.strip() for c in os.getenv("TELEGRAM_CHAT_ID", "").split(",") if c.strip()]
        self.dry = dry_run or not (self.token and self.chats)
        # Optional private chat for operational warnings (never sent to the channel)
        self.admin = os.getenv("TELEGRAM_ADMIN_CHAT_ID", "").strip()
        self.sent = 0
        self.failed: list[dict] = []   # messages to retry next run (outbox)
        self.channel_attempts = 0      # posts attempted to the channel this run
        self.channel_ok = True         # False if Telegram refused (bot removed / token revoked)
        # night hours: posts still arrive at once, but without a notification sound (the runner sets this per
        # message; breaking news stays loud). 17-19 Nov 2026 the daily fuel card buzzed phones at 01:00-02:00.
        self.quiet = False
        if self.dry:
            self.preview = ROOT / "out" / "preview.txt"
            self.preview.parent.mkdir(exist_ok=True)
            log.info("DRY RUN — messages go to %s", self.preview)

    def send(self, text: str, preview: bool = False) -> bool:
        ok = True
        for part in _split(tidy(text)):
            if self.dry:
                block = f"\n{'=' * 60}\n{part}\n"
                with open(self.preview, "a", encoding="utf-8") as f:
                    f.write(block)
                sys.stdout.buffer.write(block.encode("utf-8"))
                sys.stdout.flush()
                self.sent += 1
                continue
            for chat in self.chats:
                ok &= self._post(chat, part, preview)
        return ok

    def send_admin(self, text: str) -> bool:
        """Message to the owner's admin chat/channel only (warnings, raw news feed)."""
        text = tidy(text)
        if self.dry:
            return self.send(f"[ADMIN ONLY] {text}")
        if not self.admin:
            log.warning("ADMIN: %s", text)
            return False
        return self._post(self.admin, text, False)

    def send_photo(self, png: bytes, caption: str = "", name: str = "card") -> bool:
        """One image with an (HTML) caption — the caption can carry the whole message (max ~1024 chars)."""
        caption = tidy(caption)
        if self.dry:
            path = self.preview.parent / f"{name}.png"
            path.write_bytes(png)
            with open(self.preview, "a", encoding="utf-8") as f:
                f.write(f"\n{'=' * 60}\n[IMAGE {path.name}]\n{caption}\n")
            self.sent += 1
            return True
        ok = True
        for chat in self.chats:
            sent = self._photo(chat, png, caption, name)
            log.info("image card '%s' %s", name, "sent" if sent else "FAILED")
            ok &= sent
        return ok

    def send_poll(self, question: str, options: list[str]) -> int | None:
        """Anonymous poll in the channel (first chat). Returns the message id, -1 in a dry run, None on failure."""
        if self.dry:
            with open(self.preview, "a", encoding="utf-8") as f:
                f.write(f"\n{'=' * 60}\n[POLL] {question}\n" + "\n".join(f"  o {o}" for o in options) + "\n")
            return -1
        import json as _json
        try:
            r = http().post(f"https://api.telegram.org/bot{self.token}/sendPoll", timeout=30, data={
                "chat_id": self.chats[0], "question": question[:300], "is_anonymous": "true",
                "options": _json.dumps([{"text": o[:100]} for o in options])})
            if r.ok:
                self.sent += 1
                return r.json()["result"]["message_id"]
            log.error("Telegram poll error %s: %s", r.status_code, r.text[:200])
        except Exception as e:  # noqa: BLE001
            log.warning("Telegram poll failed: %s", e)
        return None

    def stop_poll(self, message_id: int) -> dict | None:
        """Close a poll the bot posted; returns {'options': [(text, votes)], 'total': n} or None."""
        if self.dry or message_id is None or message_id < 0:
            return None
        try:
            r = http().post(f"https://api.telegram.org/bot{self.token}/stopPoll", timeout=30,
                            data={"chat_id": self.chats[0], "message_id": message_id})
            if not r.ok:
                log.error("Telegram stopPoll error %s: %s", r.status_code, r.text[:200])
                return None
            p = r.json()["result"]
            return {"options": [(o["text"], o["voter_count"]) for o in p["options"]], "total": p["total_voter_count"]}
        except Exception as e:  # noqa: BLE001
            log.warning("Telegram stopPoll failed: %s", e)
            return None

    def send_admin_photo(self, png: bytes, caption: str = "", name: str = "card", buttons: list | None = None) -> bool:
        """Image card to the owner's admin chat only (private research, never the channel). buttons: one row of
        (label, callback data <= 64 bytes) shown under the card (trade log: took it / skipped)."""
        caption = tidy(caption)
        if self.dry:
            return self.send_photo(png, f"[ADMIN ONLY] {caption}", name=name)
        if not self.admin:
            log.warning("ADMIN image '%s' not sent: TELEGRAM_ADMIN_CHAT_ID is not set", name)
            return False
        return self._photo(self.admin, png, caption, name, buttons)

    @staticmethod
    def fits_caption(text: str) -> bool:
        return _vis(text) <= 1000

    def send_admin_plain(self, text: str) -> bool:
        """Plain-text message to the owner (keeps WhatsApp *bold* markers intact for copy-paste)."""
        text = tidy(text)
        if self.dry:
            return self.send(f"[ADMIN ONLY · plain text]\n{text}")
        if not self.admin:
            return False
        ok = True
        for i in range(0, len(text), MAX_LEN):
            ok &= self._post(self.admin, text[i:i + MAX_LEN], False, html_mode=False)
        return ok

    def send_album(self, pngs: list[bytes], caption: str = "", name: str = "card", admin_only: bool = False) -> bool:
        """Several cards as one album (caption on the first). Falls back to single photos.
        admin_only: to the owner's bot chat only (private research), never the channel."""
        pngs = [p for p in pngs if p]
        caption = tidy(caption)
        if not pngs:
            return False
        if admin_only and not self.dry and not self.admin:
            log.warning("ADMIN album '%s' not sent: TELEGRAM_ADMIN_CHAT_ID is not set", name)
            return False
        if len(pngs) > 10:  # Telegram takes at most 10 items per album (11-page notes fell back to single photos)
            ok = True
            for i in range(0, len(pngs), 10):
                ok &= self.send_album(pngs[i:i + 10], caption if i == 0 else "", name=f"{name}_{i // 10 + 1}",
                                      admin_only=admin_only)
            return ok
        if len(pngs) == 1:
            return self.send_admin_photo(pngs[0], caption, name=name) if admin_only else self.send_photo(pngs[0], caption, name=name)
        if self.dry:
            for i, p in enumerate(pngs, 1):
                self.send_photo(p, ("[ADMIN ONLY] " if admin_only and i == 1 else "") + (caption if i == 1 else ""),
                                name=f"{name}_{i}")
            return True
        import json as _json
        url = f"https://api.telegram.org/bot{self.token}/sendMediaGroup"
        media = [{"type": "photo", "media": f"attach://p{i}", **({"caption": clip(caption), "parse_mode": "HTML"}
                                                                  if i == 0 and caption else {})}
                 for i in range(len(pngs))]
        files = {f"p{i}": (f"{name}_{i}.png", p, "image/png") for i, p in enumerate(pngs)}
        ok = True
        for chat in ([self.admin] if admin_only else self.chats):
            sent = False
            for attempt in range(3):
                try:
                    r = http().post(url, data={"chat_id": chat, "media": _json.dumps(media), **self._quiet()},
                                    files=files, timeout=60)
                    if r.status_code == 429:
                        time.sleep(min(r.json().get("parameters", {}).get("retry_after", 5), 60))
                        continue
                    sent = r.ok
                    if not r.ok:
                        log.error("Telegram album error %s: %s", r.status_code, r.text[:200])
                    break
                except Exception as e:  # noqa: BLE001
                    log.warning("Telegram album failed (%s), retrying", e)
                    time.sleep(2 * (attempt + 1))
            if sent:
                self.sent += 1
                log.info("album of %d cards sent to %s", len(pngs), "admin" if admin_only else "channel")
                time.sleep(1.5)
            else:  # fall back to individual photos so the cards still arrive
                for i, p in enumerate(pngs):
                    ok &= self._photo(chat, p, caption if i == 0 else "", f"{name}_{i}")
        return ok

    def send_document(self, data: bytes, filename: str, caption: str = "", admin_only: bool = False) -> bool:
        """A file (the research note PDF) to the channel, or to the admin chat only."""
        caption = tidy(caption)
        if self.dry:
            out = ROOT / "out"
            out.mkdir(exist_ok=True)
            (out / filename).write_bytes(data)
            log.info("[dry run] document %s saved to out/", filename)
            return True
        chats = ([self.admin] if self.admin else []) if admin_only else self.chats
        ok = bool(chats)
        for chat in chats:
            ok &= self._doc(chat, data, filename, caption)
        return ok

    def send_video(self, data: bytes, filename: str = "reel.mp4", caption: str = "", admin_only: bool = True) -> bool:
        """A vertical MP4 (the 'PSX in 60 Seconds' reel); the bot chat by default."""
        caption = tidy(caption)
        if self.dry:
            out = ROOT / "out"
            out.mkdir(exist_ok=True)
            (out / filename).write_bytes(data)
            log.info("[dry run] video %s saved to out/", filename)
            return True
        chats = ([self.admin] if self.admin else []) if admin_only else self.chats
        ok = bool(chats)
        url = f"https://api.telegram.org/bot{self.token}/sendVideo"
        for chat in chats:
            try:
                r = http().post(url, data={"chat_id": chat, "caption": clip(caption), "parse_mode": "HTML",
                                           "supports_streaming": "true", "width": 1080, "height": 1920, **self._quiet()},
                                files={"video": (filename, data, "video/mp4")}, timeout=120)
                if not r.ok:
                    log.error("Telegram video error %s: %s", r.status_code, r.text[:200])
                ok &= r.ok
            except Exception as e:  # noqa: BLE001
                log.error("Telegram video failed: %s", e)
                ok = False
        return ok

    def _quiet(self) -> dict:
        return {"disable_notification": "true"} if self.quiet else {}

    def _doc(self, chat: str, data: bytes, filename: str, caption: str) -> bool:
        url = f"https://api.telegram.org/bot{self.token}/sendDocument"
        for attempt in range(3):
            try:
                r = http().post(url, data={"chat_id": chat, "caption": clip(caption), "parse_mode": "HTML",
                                           **self._quiet()},
                                files={"document": (filename, data, "application/pdf")}, timeout=60)
                if r.status_code == 429:
                    time.sleep(min(r.json().get("parameters", {}).get("retry_after", 5), 60))
                    continue
                if not r.ok:
                    log.error("Telegram document error %s: %s", r.status_code, r.text[:200])
                    return False
                self.sent += 1
                time.sleep(1.1)
                return True
            except Exception as e:  # noqa: BLE001
                log.warning("Telegram document failed (%s), retrying", e)
                time.sleep(2 * (attempt + 1))
        return False

    def _photo(self, chat: str, png: bytes, caption: str, name: str, buttons: list | None = None) -> bool:
        url = f"https://api.telegram.org/bot{self.token}/sendPhoto"
        extra = {}
        if buttons:
            import json as _json
            rows = buttons if isinstance(buttons[0], list) else [buttons]   # one row, or a list of rows
            extra["reply_markup"] = _json.dumps({"inline_keyboard": [[{"text": t, "callback_data": d[:64]}
                                                                      for t, d in row] for row in rows if row]})
        for attempt in range(3):
            try:
                r = http().post(url, data={"chat_id": chat, "caption": clip(caption), "parse_mode": "HTML",
                                           **self._quiet(), **extra},
                                files={"photo": (f"{name}.png", png, "image/png")}, timeout=40)
                if r.status_code == 429:
                    time.sleep(min(r.json().get("parameters", {}).get("retry_after", 5), 60))
                    continue
                if not r.ok:
                    log.error("Telegram photo error %s: %s", r.status_code, r.text[:200])
                    return False
                self.sent += 1
                time.sleep(1.1)
                return True
            except Exception as e:  # noqa: BLE001
                log.warning("Telegram photo failed (%s), retrying", e)
                time.sleep(2 * (attempt + 1))
        return False

    def _post(self, chat: str, text: str, preview: bool, html_mode: bool = True) -> bool:
        url = f"https://api.telegram.org/bot{self.token}/sendMessage"
        payload = {"chat_id": chat, "text": text, "disable_web_page_preview": not preview}
        if self.quiet:
            payload["disable_notification"] = True
        if html_mode:
            payload["parse_mode"] = "HTML"
        for attempt in range(4):
            try:
                r = http().post(url, json=payload, timeout=20)
                if r.status_code == 429:
                    wait = r.json().get("parameters", {}).get("retry_after", 5)
                    time.sleep(min(wait, 60))
                    continue
                if r.status_code == 400 and "parse" in r.text.lower():
                    # Malformed HTML — resend as plain text rather than lose it
                    payload.pop("parse_mode", None)
                    continue
                if chat != self.admin:
                    self.channel_attempts += 1
                if not r.ok:
                    log.error("Telegram error %s: %s", r.status_code, r.text[:200])
                    if chat != self.admin and r.status_code in (400, 401, 403) and "parse" not in r.text.lower():
                        self.channel_ok = False
                    if r.status_code >= 500 and chat != self.admin:
                        self.failed.append({"chat": chat, "text": text, "ts": int(time.time())})
                    return False
                self.sent += 1
                time.sleep(1.1)  # stay well under channel rate limits
                return True
            except Exception as e:  # noqa: BLE001
                log.warning("Telegram send failed (%s), retrying", e)
                time.sleep(2 * (attempt + 1))
        if chat != self.admin:
            # network trouble: keep it for the next run instead of losing the message
            self.failed.append({"chat": chat, "text": text, "ts": int(time.time())})
        return False

    def retry_outbox(self, outbox: list[dict]) -> list[dict]:
        """Resend messages that failed in earlier runs (max 6h old). Returns what still failed."""
        if self.dry or not outbox:
            return []
        for m in outbox:
            if time.time() - m["ts"] < 6 * 3600:
                n = len(self.failed)
                if not self._post(m["chat"], m["text"], False) and len(self.failed) > n:
                    self.failed[-1]["ts"] = m["ts"]  # keep original age so it expires after 6h
        return []


def find_chats() -> None:
    """Print chats the bot has seen — helps find a private channel's numeric id."""
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        print("Set TELEGRAM_BOT_TOKEN in .env first.")
        return
    r = http().get(f"https://api.telegram.org/bot{token}/getUpdates", timeout=20).json()
    if not r.get("ok"):
        print("Telegram error:", r)
        return
    found = {}
    for u in r.get("result", []):
        for k in ("message", "channel_post", "my_chat_member", "edited_channel_post"):
            if k in u:
                c = u[k]["chat"]
                found[c["id"]] = (c.get("type"), c.get("title") or c.get("username") or c.get("first_name") or "")
    if not found:
        print("No chats yet. Open your bot in Telegram, press START (or send 'hi'), then run this again "
              "within 24 hours.")
    for cid, (kind, name) in found.items():
        if kind == "private":
            # Don't print personal ids in (public) logs — send the id to that person instead.
            http().post(f"https://api.telegram.org/bot{token}/sendMessage", timeout=20, json={
                "chat_id": cid,
                "text": f"👋 Your personal chat ID is: {cid}\n\nCopy this number into the GitHub secret "
                        f"TELEGRAM_ADMIN_CHAT_ID to receive private health alerts and WhatsApp-ready copies."})
            masked = str(cid)[:2] + "*" * max(len(str(cid)) - 4, 0) + str(cid)[-2:]
            print(f"{masked}  ->  private chat (full id sent to that person in Telegram)")
        else:
            print(f"{cid}  ->  {kind}: {name}")


def where_is() -> None:
    """Which chats the secrets point to (type and name only; never the full id, logs are public), plus a
    test message to the admin and research chats so the owner can see where they are."""
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        print("TELEGRAM_BOT_TOKEN is not set.")
        return
    me = http().get(f"https://api.telegram.org/bot{token}/getMe", timeout=20).json()
    print("Bot:", "@" + me["result"].get("username", "?") if me.get("ok") else me)
    for name in ("TELEGRAM_CHAT_ID", "TELEGRAM_ADMIN_CHAT_ID", "TELEGRAM_RESEARCH_CHAT_ID"):
        cid = os.getenv(name, "").split(",")[0].strip()
        if not cid:
            print(f"{name}: not set")
            continue
        r = http().get(f"https://api.telegram.org/bot{token}/getChat", params={"chat_id": cid}, timeout=20).json()
        if not r.get("ok"):
            print(f"{name}: Telegram cannot reach it ({r.get('description')}), id ends ...{cid[-3:]}")
            continue
        c = r["result"]
        what = ("a person's private chat with the bot (look in Telegram under the bot's name)" if c["type"] == "private"
                else f'{c["type"]} "{c.get("title", "")}"')
        extra = ""
        if c["type"] != "private":
            n = http().get(f"https://api.telegram.org/bot{token}/getChatMemberCount", params={"chat_id": cid},
                           timeout=20).json().get("result")
            extra = f", {n} members" + (f", public link t.me/{c['username']}" if c.get("username") else ", private (no public link)")
        print(f"{name}: {what}{extra}, id ends ...{cid[-3:]}")
        if name != "TELEGRAM_CHAT_ID":
            label = "admin messages (warnings, raw news feed, Swing Radar)" if "ADMIN" in name else "Research Lab cards"
            ok = http().post(f"https://api.telegram.org/bot{token}/sendMessage", timeout=20, json={
                "chat_id": cid, "text": f"Delivery check: {label} come to THIS chat."}).json().get("ok")
            print(f"   test message sent: {ok}")
