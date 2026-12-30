"""Commands from the owner's private chat with the bot (TELEGRAM_ADMIN_CHAT_ID only), so the system can be
used from the phone without opening GitHub:

  STCL   or   /analyse STCL,LUCK     Research Lab card(s) for any stock now (starts lab.yml, about 3-6 minutes)
  /trade MLCF                        trade card (buy range, closing stop, targets) for any stock, within a minute
  /zones                             shares in their accumulation zone now, record of the alerts
  /fair FFC, MEBL                    fair value and the right price to buy (up to 5 shares), within a minute
  /note FABL                         Stock of the Day note preview for that company, to this chat only
  /report SYS                        full research report (10+ pages + PDF) with a short plain-words summary
  /portfolio + holdings, or a CSV / Excel file from the broker: full portfolio review, 8 pages (lab.yml)
  /broker                     every broker's active calls now, and their record; /broker active = only the active ones
  /broker JS, /broker FFC     one broker, or every broker on one stock: live targets, earlier calls and what happened;
                                     a broker's research PDF sent to the chat is read, saved and scored
  /levels                            last night's Research Lab levels with live prices
  /bought FFC 100 @ 560, /sold FFC @ 610, /positions   your positions; sell reminders from the two-engine calls
  /status                           is everything running? today's numbers
  /help                              this list

Messages from anyone else are ignored: never answered and never logged (Actions logs are public). Checked at
the start of every pass of the news loop; between passes the loop long-polls Telegram (`wait`), so a command
is picked up within seconds. Workflows are started with the job's own GITHUB_TOKEN (never logged), at most
`commands.max_per_day` a day.
"""
from __future__ import annotations

import os
import re
import time
from datetime import datetime

from .common import esc, http, log

_OFFSET: dict = {"next": None}   # next update id; also in state 'tg_offset' so a new job does not re-read

HELP = ("<b>Commands</b> (only this chat can use them)\n"
        "<b>/myportfolio</b> + one stock per line (FFC 140 @ 538 sell 622 666 stop 543): your portfolio and plan; "
        "/myreport: today's report\n"
        "<b>/lp</b>: the long dividend plan, kept apart from your portfolio: buying prices, checks, what to do today. "
        "/lpbuy FFC 100 @ 500, /lpsell FFC 100 @ 600, /lpdiv FFC 2500 record what you did\n"
        "<b>/trade MLCF</b>: trade card for any stock (buy range, closing stop, targets), within a minute\n"
        "<b>/fair FFC, MEBL</b>: fair value and the right price to buy, up to 5 shares, within a minute\n"
        "<b>/zones</b>: shares in their accumulation zone now, and how our alerts did\n"
        "<b>STCL</b> or <b>/analyse STCL,LUCK</b>: Research Lab card for any stock, now (about 3-6 minutes)\n"
        "<b>/report SYS</b>: full research report with a short summary on top (about 6-8 minutes)\n"
        "<b>/predict SYS</b>: prediction card, odds from history for the next 1-3 months (about 4-5 minutes)\n"
        "<b>/note FABL</b>: Stock of the Day note preview for that company, to this chat only (about 5 minutes)\n"
        "<b>/portfolio</b> then one holding per line (FFC 500 @ 450, MEBL 800, OGDC 20%, cash 100000), or send the "
        "broker's CSV / Excel file: full portfolio review, 8 pages (about 6-8 minutes). <b>/portfolio</b> alone "
        "repeats the last one\n"
        "<b>/plan</b>: an investment plan for your goal, time and risk (send /plan to get the questions)\n"
        "<b>/broker</b>: the brokers' active calls now and their record; <b>/broker AKD</b> for one broker, <b>/broker FFC</b> "
        "for one stock. Send a broker's research PDF here and its calls are read, saved and scored\n"
        "<b>/calls</b>: every swing call we made, running with live prices and closed with the result\n"
        "<b>/levels</b>: last night's Research Lab levels with live prices\n"
        "<b>/bought FFC 100 @ 560</b>: save a purchase (quantity and price optional); the bot reminds you when the "
        "two-engine model sells it. <b>/sold FFC @ 610</b> closes it, <b>/positions</b> lists them\n"
        "<b>/mytrades</b>: the calls you marked 'Took it' or 'Skipped' (buttons under trade and Conviction cards)\n"
        "<b>/holdings</b>: news check on your saved portfolio now (negative news, board meetings, ex-dates)\n"
        "<b>/status</b>: is everything running, today's numbers\n"
        "<b>/help</b>: this list")


MENU = [("fair", "Right price to buy: /fair FFC"), ("zones", "Shares in their accumulation zone"), ("calls", "Our swing calls and how they did"), ("trade", "Trade card for a stock: /trade MLCF"), ("predict", "Prediction card: /predict SYS"),
        ("analyse", "Research Lab card: /analyse STCL"), ("report", "Full research report: /report SYS"),
        ("levels", "Latest levels with live prices"), ("myreport", "My portfolio report now"),
        ("myportfolio", "My saved portfolio"), ("lp", "Long plan: prices, checks, what to do"),
        ("lpbuy", "Long plan, save a purchase: /lpbuy FFC 100 @ 500"), ("positions", "Stocks I bought and when to sell"),
        ("bought", "Save a purchase: /bought FFC 100 @ 560"), ("sold", "Save a sale: /sold FFC @ 610"),
        ("holdings", "News check on my stocks"), ("broker", "Brokers' active calls and record: /broker FFC"),
        ("portfolio", "Full portfolio review"), ("plan", "Investment plan for a goal"),
        ("mytrades", "Calls I took or skipped"), ("note", "Stock of the Day preview: /note FABL"),
        ("status", "Is everything running"), ("help", "All commands")]


def set_menu(state) -> None:
    """The list Telegram shows when the owner types '/' (only in the owner's chat); sent again when it changes."""
    import json
    import zlib
    stamp = zlib.crc32(json.dumps(MENU).encode())
    if state.data.get("tg_menu") == stamp or not _admin():
        return
    if _api("setMyCommands", commands=[{"command": c, "description": d} for c, d in MENU],
            scope={"type": "chat", "chat_id": _admin()}):
        state.data["tg_menu"] = stamp
        log.info("owner command menu set (%d commands)", len(MENU))


def _admin() -> str:
    return os.getenv("TELEGRAM_ADMIN_CHAT_ID", "").strip()


def _api(method: str, **params):
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        return None
    try:
        r = http().post(f"https://api.telegram.org/bot{token}/{method}", json=params,
                        timeout=int(params.get("timeout", 0)) + 15)
        j = r.json()
        return j.get("result") if j.get("ok") else None
    except Exception as e:  # noqa: BLE001  (the message never contains the token)
        log.warning("Telegram %s failed: %s", method, type(e).__name__)
        return None


def wait(seconds: float) -> bool:
    """Sleep up to `seconds`, but return True at once if a new Telegram message is waiting (it is NOT consumed
    here: the next pass reads and answers it). Used by the loop between passes."""
    end = time.time() + seconds
    adm = "" if os.environ.get("PIPELINE_REHEARSAL") else _admin()  # a rehearsal must never read the owner's messages
    while _OFFSET["next"] is not None and adm and end - time.time() >= 2:
        ups = _api("getUpdates", offset=_OFFSET["next"], timeout=int(end - time.time()), limit=10,
                   allowed_updates=["message", "callback_query"])
        if ups is None:
            break  # Telegram not reachable: plain sleep
        if not ups:
            return False  # nothing came in the whole time
        if any(str(((u.get("message") or (u.get("callback_query") or {}).get("message") or {}).get("chat") or {})
                   .get("id")) == adm for u in ups):
            return True
        _OFFSET["next"] = ups[-1]["update_id"] + 1  # someone else: ignore while waiting (the next pass discards it)
    left = end - time.time()
    if left > 0:
        time.sleep(left)
    return False


def handle(state, sender, cfg: dict, now: datetime) -> int:
    """Read new messages; answer the owner's commands. Returns how many were answered."""
    adm = _admin()
    if sender.dry or not adm or not (cfg.get("commands") or {}).get("enabled", True) or os.environ.get("PIPELINE_REHEARSAL"):
        return 0  # a rehearsal (test chat) must not take the owner's commands away from the live loop
    set_menu(state)
    params = {"timeout": 0, "allowed_updates": ["message", "callback_query"]}
    if state.data.get("tg_offset"):
        params["offset"] = state.data["tg_offset"]
    ups = _api("getUpdates", **params)
    if ups is None:
        return 0
    n, pdfs = 0, []
    for u in ups:
        state.data["tg_offset"] = u["update_id"] + 1
        if u.get("callback_query"):
            n += _button(u["callback_query"], state, adm, now)
            continue
        m = u.get("message") or {}
        if str((m.get("chat") or {}).get("id")) != adm:
            continue
        if time.time() - m.get("date", 0) > 1800:
            continue  # sent while the loop was down: too old to act on
        text = (m.get("text") or m.get("caption") or "").strip()
        if (m.get("document") or {}).get("mime_type") == "application/pdf" or \
                str((m.get("document") or {}).get("file_name") or "").lower().endswith(".pdf"):
            pdfs.append(m["document"])   # a broker's report: several sent together become one run
            continue
        if m.get("document"):
            got = _document(m["document"])
            if got is None:
                sender.send_admin("I could not read that file. Send a CSV or Excel file with symbol and quantity "
                                  "columns (cost optional), or type the holdings after /portfolio.")
                n += 1
                continue
            text = "/portfolio\n" + got
        if not text:
            continue
        try:
            reply = respond(text, state, cfg, now)
        except Exception as e:  # noqa: BLE001
            log.exception("command failed")
            reply = f"That did not work ({esc(type(e).__name__)}). Try again in a minute."
        if isinstance(reply, tuple):  # a card: (png, caption); png None = text only
            png, cap = reply
            if png is None or not sender.send_admin_photo(png, cap, name="trade_card"):
                sender.send_admin(cap)
            n += 1
        elif reply:
            sender.send_admin(reply)
            n += 1
    if pdfs:
        sender.send_admin(_broker_pdfs(pdfs, state, cfg, now))
        n += 1
    _OFFSET["next"] = state.data.get("tg_offset") or 0
    return n


def swing_calls() -> str:
    from . import callwatch, swingcall
    d = callwatch.load(force=True)
    bk = (d or {}).get("swing_book")
    if bk is None and d:      # a calls file written before the full book was added: the running calls are there
        bk = [swingcall.levels({k: v for k, v in c.items() if v is not None}) for c in d.get("calls") or [] if c["kind"] == "swing" and c["status"] == "waiting"]
    if bk is None:
        return "The calls file is not readable right now. Try again in a few minutes."
    px = {}
    try:
        from .levelwatch import live_prices
        from .sources import scs
        need = {c["sym"] for c in bk if c["status"] in ("waiting", "open", "selling")}
        px, _ = live_prices(scs.kse100_view_cached(), need) if need else ({}, "")
    except Exception:  # noqa: BLE001
        log.exception("swing calls: live prices failed, last closes used")
    return swingcall.book_text(bk, px)


def _dispatch_room(state, cfg: dict, now: datetime) -> dict | None:
    """Today's count of on-request runs, or None when the daily limit is used up."""
    used = state.data.get("tg_dispatch") or {}
    if used.get("d") != f"{now:%Y-%m-%d}":
        used = {"d": f"{now:%Y-%m-%d}", "n": 0}
    return used if used["n"] < int((cfg.get("commands") or {}).get("max_per_day", 12)) else None


def _broker_pdfs(docs: list[dict], state, cfg: dict, now: datetime) -> str:
    """Broker reports sent to the chat -> one Lab run that reads them. GitHub keeps only one waiting run per workflow,
    so every run gets all reports of the last 2 hours (those already read are skipped there)."""
    import json

    from .pf import encrypt
    big = [d for d in docs if (d.get("file_size") or 0) > 20_000_000]
    docs = [d for d in docs if d not in big]
    if not docs:
        return "That PDF is over 20 MB, the most Telegram lets a bot open. Send the pages with the recommendations."
    box = [x for x in state.data.get("broker_inbox") or [] if time.time() - x["ts"] < 7200]
    have = {x["u"] for x in box}
    box += [{"id": d["file_id"], "u": d.get("file_unique_id") or d["file_id"][-16:], "n": (d.get("file_name") or "")[:60],
             "ts": int(time.time())} for d in docs if (d.get("file_unique_id") or d["file_id"][-16:]) not in have]
    state.data["broker_inbox"] = box[-10:]
    used = _dispatch_room(state, cfg, now)
    if used is None:
        return "Today's limit of on-request runs is used up. Send the PDF again tomorrow."
    try:
        enc = encrypt("/brokerpdf\n" + json.dumps([{k: x[k] for k in ("id", "u", "n")} for x in state.data["broker_inbox"]]))
    except Exception as e:  # noqa: BLE001
        log.warning("broker report: encryption failed: %s", type(e).__name__)
        return "Could not prepare it here (encryption unavailable). Try again later."
    ok, why = dispatch("lab.yml", {"command": "lab", "portfolio": "enc:" + enc})
    if not ok:
        return f"Could not start it: {esc(why)}. Try again in a few minutes."
    used["n"] += 1
    state.data["tg_dispatch"] = used
    log.info("owner command: broker report")
    return (f"Reading {len(docs)} broker report{'s' if len(docs) > 1 else ''}: the calls in it, and that broker's earlier calls with "
            "what happened to them. About 3-5 minutes.")


# ---------------------------------------------------------------- trade log buttons (took it / skipped)
LOG_KINDS = {"tc": "trade card", "cv": "Conviction A"}


def log_buttons(kind: str, sym: str, sess) -> list[tuple[str, str]]:
    """The two buttons under a private call card; the data is short (Telegram allows 64 bytes)."""
    d = f"{sess:%Y%m%d}" if hasattr(sess, "strftime") else str(sess).replace("-", "")[:8]
    return [("Took it", f"tl|t|{kind}|{sym}|{d}"), ("Skipped", f"tl|s|{kind}|{sym}|{d}")]


def _button(cq: dict, state, adm: str, now: datetime) -> int:
    """A tap on 'Took it' / 'Skipped': logged privately (state trade_log, sealed), answered with a short toast."""
    chat = str(((cq.get("message") or {}).get("chat") or {}).get("id"))
    parts = (cq.get("data") or "").split("|")
    if chat == adm and len(parts) == 4 and parts[0] == "ep":   # two-engine card: 'Bought X' / 'Sold X'
        from . import positions
        _, ans, sym, _d = parts
        if ans == "b":
            positions.bought(state, sym, None, None, now, src="button")
            msg = f"Saved: you hold {sym}. You get a reminder when the model sells it."
        else:
            positions.sold(state, sym, None, now)
            msg = f"Saved: sold {sym}. Send /sold {sym} @ price next time to keep your result."
        _api("answerCallbackQuery", callback_query_id=cq.get("id"), text=msg)
        log.info("owner command: position button")
        return 1
    if chat != adm or len(parts) != 5 or parts[0] != "tl":
        return 0
    _, ans, kind, sym, d = parts
    day = f"{d[:4]}-{d[4:6]}-{d[6:8]}"
    rows = [r for r in state.data.get("trade_log") or [] if not (r["sym"] == sym and r["kind"] == kind and r["date"] == day)]
    rows.append({"sym": sym, "kind": kind, "date": day, "took": ans == "t", "ts": int(time.time())})
    state.data["trade_log"] = rows[-500:]
    _api("answerCallbackQuery", callback_query_id=cq.get("id"),
         text=f"Saved: {'took' if ans == 't' else 'skipped'} {sym} ({LOG_KINDS.get(kind, kind)} of {day})")
    log.info("owner command: trade log button")
    return 1


def trade_log_text(state) -> str:
    rows = state.data.get("trade_log") or []
    if not rows:
        return ("No calls marked yet. Tap 'Took it' or 'Skipped' under a trade card or Conviction card, and the "
                "record will compare the calls you took with the ones you skipped.")
    took = [r for r in rows if r["took"]]
    out = [f"<b>Your call log</b>: {len(took)} taken, {len(rows) - len(took)} skipped"]
    for r in sorted(rows, key=lambda r: r["date"], reverse=True)[:20]:
        out.append(esc(f"{r['date']} {r['sym']} ({LOG_KINDS.get(r['kind'], r['kind'])}): "
                       f"{'took it' if r['took'] else 'skipped'}"))
    out.append("<i>Private. Results of each call are in the track record (lab --record).</i>")
    return "\n".join(out)


def _document(doc: dict) -> str | None:
    """A holdings file sent to the bot (CSV, TXT, XLSX; at most 1 MB) -> holdings text."""
    from .pf import holdings
    name = doc.get("file_name") or "file"
    if (doc.get("file_size") or 0) > 1_000_000 or not name.lower().endswith((".csv", ".txt", ".xlsx", ".xlsm")):
        return None
    f = _api("getFile", file_id=doc.get("file_id"))
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not f or not f.get("file_path") or not token:
        return None
    try:
        r = http().get(f"https://api.telegram.org/file/bot{token}/{f['file_path']}", timeout=30)
        r.raise_for_status()
        return holdings.from_file(name, r.content) or None
    except Exception as e:  # noqa: BLE001
        log.warning("document download failed: %s", type(e).__name__)
        return None


def _portfolio(arg: str, used: dict) -> str:
    """Check the holdings here (quick reply on mistakes), then start the review with them ENCRYPTED."""
    from .pf import encrypt, holdings
    if not arg.strip():
        ok, why = dispatch("lab.yml", {"command": "lab", "portfolio": "saved"})
        if ok:
            used["n"] += 1
        return ("Reviewing your last portfolio again: the report arrives here in about 6-8 minutes."
                if ok else f"Could not start it: {esc(why)}.")
    hold, cash, mode, probs = holdings.parse(arg)
    if not hold or mode == "mixed":
        return ("I could not read the holdings" + (f" ({esc('; '.join(probs[:3]))})" if probs else "") +
                ". Send <b>/portfolio</b> and then one holding per line, for example:\nFFC 500 @ 450\nMEBL 800\n"
                "OGDC 1000 @ 220\ncash 100000\n(or percentages: FFC 20%, ...; or the broker's CSV / Excel file)")
    known = _known()
    unknown = [h["sym"] for h in hold if known and h["sym"] not in known]
    if unknown:
        return f"Not PSX symbols I can find: {esc(', '.join(unknown[:8]))}. Please check and send again."
    if len(hold) > 60:
        return "That is more than 60 holdings; please send the largest 60."
    try:
        enc = encrypt(arg)
    except Exception as e:  # noqa: BLE001
        log.warning("portfolio encryption failed: %s", type(e).__name__)
        return "Could not prepare the review here (encryption unavailable). Try again later."
    ok, why = dispatch("lab.yml", {"command": "lab", "portfolio": "enc:" + enc})
    if not ok:
        return f"Could not start it: {esc(why)}. Try again in a few minutes."
    used["n"] += 1
    note = f" ({len(probs)} line{'s' if len(probs) > 1 else ''} skipped: {esc(probs[0])})" if probs else ""
    return (f"Reviewing your portfolio of {len(hold)} stocks{' plus cash' if cash else ''}{note}: performance, risk, "
            "stress tests, fundamentals and the rule check. The 8-page report arrives here in about 6-8 minutes.")


def _symbols(arg: str) -> list[str]:
    return list(dict.fromkeys(x for x in re.split(r"[\s,]+", arg.upper()) if x))[:3]


def _known() -> set[str]:
    from .sources import scs
    try:
        return {(r.get("company_code") or "").strip() for r in scs.daily_activity() if r.get("company_code")}
    except Exception:  # noqa: BLE001
        return set()


def respond(text: str, state, cfg: dict, now: datetime) -> str:
    """The reply to one message (also starts the workflow it asks for)."""
    cmd, _, arg = re.sub(r"^(\S+)\s+", r"\1 ", text.strip()).partition(" ")   # '/predict' + the stock on the next line works too
    cmd = cmd.lstrip("/").split("@")[0].lower()
    if cmd in ("help", "start", "menu", "commands", "?"):
        return HELP
    if cmd in ("status", "health"):
        return status(state, now)
    if cmd in ("calls", "ourcalls", "swingcalls", "scoreboard"):
        return swing_calls()
    if cmd in ("zones", "zone", "accumulation", "acc"):
        from . import zonewatch
        from .levelwatch import live_prices
        from .sources import scs
        try:
            px = live_prices(scs.kse100_view_cached(), set((zonewatch.load().get("shares") or {})))[0]
        except Exception:  # noqa: BLE001
            px = {}
        return zonewatch.status(state, px)
    if cmd in ("levels", "level"):
        return levels(now)
    if cmd in ("mytrades", "tradelog", "taken", "log"):
        return trade_log_text(state)
    if cmd.split("\n")[0] in ("myportfolio", "myp", "mypf", "setpf", "book"):
        from . import myportfolio
        body = re.sub(r"^/?\s*(myportfolio|myp|mypf|setpf|book)(@\w+)?", "", text.strip(), flags=re.I).strip()
        return myportfolio.set_book(state, body, now) if body else myportfolio.book_text(state)
    if re.fullmatch(r"lp(buy|sell|div)?", cmd.split("\n")[0]):
        from . import longplan
        c0 = cmd.split("\n")[0]
        body = re.sub(r"^/?\s*lp(buy|sell|div)?(@\w+)?", "", text.strip(), flags=re.I).strip()
        if c0 != "lp":
            return longplan.record(state, c0, body, now)
        if body:
            return longplan.set_plan(state, body, now, _known())
        from .sources import scs
        try:
            view = scs.kse100_view_cached()
        except Exception:  # noqa: BLE001
            view = []
        return longplan.report(now, state, cfg, view, force=True)
    if cmd in ("myreport", "pfreport", "today"):
        from . import myportfolio
        from .sources import scs
        try:
            view = scs.kse100_view_cached() if hasattr(scs, "kse100_view_cached") else scs.kse100_view()
        except Exception:  # noqa: BLE001
            view = []
        return myportfolio.report(now, state, cfg, view, force=True)
    if cmd in ("bought", "buy", "sold", "sell", "positions", "position", "pos", "mypos"):
        from . import positions
        if cmd in ("positions", "position", "pos", "mypos"):
            return positions.text(state, now)
        sym, qty, px = positions.parse(arg)
        if not sym:
            return ("Send it like this: /bought FFC 100 @ 560 (quantity and price optional), or /sold FFC @ 610.")
        if cmd in ("bought", "buy"):
            return positions.bought(state, sym, qty, px, now)
        if px is not None and qty:   # '/sold FFC 10 @ 620' = part of the position
            return positions.sold(state, sym, px, now, qty=qty)
        return positions.sold(state, sym, px if px is not None else qty, now)
    if cmd in ("broker", "brokers", "brk"):
        what = ",".join(re.findall(r"[A-Za-z0-9]{2,12}", arg.upper())[:3])
        used = _dispatch_room(state, cfg, now)
        if used is None:
            return "Today's limit of on-request runs is used up. Tomorrow again."
        ok, why = dispatch("lab.yml", {"command": "brokers", "symbol": what})
        if not ok:
            return f"Could not start it: {esc(why)}. Try again in a few minutes."
        used["n"] += 1
        state.data["tg_dispatch"] = used
        log.info("owner command: brokers")
        return f"Reading the latest broker calls{' for ' + esc(what) if what and what != 'ACTIVE' else ''} and their record. About 3 minutes."
    if cmd in ("trade", "t", "tc", "setup", "call"):
        return _trade(arg, state, cfg, now)
    if cmd in ("fair", "value", "fairvalue", "price", "rightprice", "fv"):
        from . import rightprice
        syms, known = _symbols(arg)[:5], _known()
        if not syms:
            return "Which stock? For example: <b>/fair FFC, MEBL</b>"
        if wrong := [s for s in syms if known and s not in known]:
            return f"{esc(', '.join(wrong))}: not a PSX symbol I can find in today's market data. Check the spelling."
        log.info("owner command: fair value")
        return rightprice.message(syms, state.data.setdefault("fair_log", {}), f"{now:%d %b %Y}")
    if cmd in ("holdings", "mynews", "hw"):
        from . import holdwatch
        return holdwatch.check(now, state, cfg, force=True) or "Holdings watch: nothing to report."
    if cmd.split("\n")[0] in ("plan", "invest", "build"):
        from .pf import encrypt, profile
        body = re.sub(r"^/?\s*(plan|invest|build)(@\w+)?", "", text.strip(), flags=re.I).strip()
        if ":" not in body:
            return "<b>Investment plan</b>\n" + esc(profile.HELP)
        a, hold, _ = profile.parse(body)
        if not a.get("amount") and not hold:
            return "Please give the amount to invest (amount: 1000000).\n\n" + esc(profile.HELP)
        day = f"{now:%Y-%m-%d}"
        used = state.data.get("tg_dispatch") or {}
        if used.get("d") != day:
            used = {"d": day, "n": 0}
        if used["n"] >= int((cfg.get("commands") or {}).get("max_per_day", 12)):
            return "Today's limit of on-request runs is used up. Tomorrow again."
        try:
            enc = encrypt("/plan\n" + body)
        except Exception as e:  # noqa: BLE001
            log.warning("plan encryption failed: %s", type(e).__name__)
            return "Could not prepare the plan here (encryption unavailable). Try again later."
        ok, why = dispatch("lab.yml", {"command": "lab", "portfolio": "enc:" + enc})
        if not ok:
            return f"Could not start it: {esc(why)}. Try again in a few minutes."
        used["n"] += 1
        state.data["tg_dispatch"] = used
        prof = profile.score(a)
        log.info("owner command: plan")
        return (f"Building your investment plan ({esc(prof['name'].lower())} profile, {prof['years']:g} years"
                + (", with a switch plan for your holdings" if hold else "") + "): risk profile, asset mix, stock list, "
                "projection and a full risk check. It arrives here in about 6-10 minutes.")
    if cmd.split("\n")[0] in ("portfolio", "pf", "folio", "holdings"):
        day = f"{now:%Y-%m-%d}"
        used = state.data.get("tg_dispatch") or {}
        if used.get("d") != day:
            used = {"d": day, "n": 0}
        cap = int((cfg.get("commands") or {}).get("max_per_day", 12))
        if used["n"] >= cap:
            return f"Today's limit of {cap} on-request runs is used up. Tomorrow again."
        body = re.sub(r"^/?\s*(portfolio|pf|folio|holdings)(@\w+)?", "", text.strip(), flags=re.I)
        reply = _portfolio(body, used)
        state.data["tg_dispatch"] = used
        log.info("owner command: portfolio")
        return reply
    if cmd in ("analyse", "analyze", "a", "lab", "stock"):
        syms, what = _symbols(arg), "lab"
    elif cmd in ("note", "sotd"):
        syms, what = _symbols(arg)[:1], "note"
    elif cmd in ("report", "research", "deep", "r"):
        syms, what = _symbols(arg)[:1], "report"
    elif cmd in ("predict", "prediction", "odds", "outlook", "p"):
        syms, what = _symbols(arg)[:3], "predict"
    elif re.fullmatch(r"[A-Za-z0-9]{2,10}([\s,]+[A-Za-z0-9]{2,10}){0,2}", text.strip()):
        syms, what = _symbols(text), "lab"   # a bare ticker (or two or three)
    else:
        return "I did not understand that.\n\n" + HELP
    if not syms:
        return ("Which stock? For example: <b>/report SYS</b>" if what == "report" else
                "Which stock? For example: <b>/predict SYS</b>" if what == "predict" else
                "Which stock? For example: <b>/analyse STCL</b>") + "\n\n" + HELP
    known = _known()
    if known and not text.startswith("/") and not any(s in known for s in syms):
        return "I did not understand that.\n\n" + HELP  # ordinary words ('hi there'), not tickers
    unknown = [s for s in syms if known and s not in known]
    if unknown:
        return (f"{esc(', '.join(unknown))}: not a PSX symbol I can find in today's market data. "
                "Check the spelling (PSX symbols, e.g. LUCK, FFC, STCL).")
    day = f"{now:%Y-%m-%d}"
    used = state.data.get("tg_dispatch") or {}
    if used.get("d") != day:
        used = {"d": day, "n": 0}
    cap = int((cfg.get("commands") or {}).get("max_per_day", 12))
    if used["n"] >= cap:
        return f"Today's limit of {cap} on-request runs is used up (it protects the free GitHub minutes). Tomorrow again."
    if what == "lab":
        ok, why = dispatch("lab.yml", {"command": "lab", "symbol": ",".join(syms)})
        msg = (f"Analysing <b>{esc(', '.join(syms))}</b> now: the Research Lab card"
               f"{'s arrive' if len(syms) > 1 else ' arrives'} here in about {3 + 2 * len(syms)} minutes.")
    elif what == "predict":
        ok, why = dispatch("lab.yml", {"command": "predict", "symbol": ",".join(syms)})
        msg = (f"Working out the odds for <b>{esc(', '.join(syms))}</b>: the prediction card"
               f"{'s arrive' if len(syms) > 1 else ' arrives'} here in about 4-5 minutes.")
    elif what == "report":
        ok, why = dispatch("stock.yml", {"command": "report", "symbol": syms[0]})
        msg = (f"Preparing a full research report on <b>{esc(syms[0])}</b>: the pages, the PDF and a short "
               "summary arrive here in about 6-8 minutes.")
    else:
        ok, why = dispatch("stock.yml", {"command": "sotd --preview", "symbol": syms[0]})
        msg = (f"Preparing a Stock of the Day note on <b>{esc(syms[0])}</b> (preview, to this chat only): "
               "about 5 minutes.")
    if not ok:
        return f"Could not start it: {esc(why)}. Try again in a few minutes."
    used["n"] += 1
    state.data["tg_dispatch"] = used
    log.info("owner command: %s started", what)
    return msg


def _trade(arg: str, state, cfg: dict, now: datetime):
    """/trade SYM: the trade card made right here in the news loop (no workflow), one stock per message."""
    from . import tradecard
    syms = _symbols(arg)[:1]
    if not syms:
        return "Which stock? For example: <b>/trade MLCF</b>"
    known = _known()
    if known and syms[0] not in known:
        return (f"{esc(syms[0])}: not a PSX symbol I can find in today's market data. "
                "Check the spelling (PSX symbols, e.g. MLCF, LUCK, FFC).")
    day = f"{now:%Y-%m-%d}"
    used = state.data.get("tg_trade") or {}
    if used.get("d") != day:
        used = {"d": day, "n": 0}
    cap = int((cfg.get("commands") or {}).get("trade_per_day", 25))
    if used["n"] >= cap:
        return f"Today's limit of {cap} trade cards is used up. Tomorrow again."
    used["n"] += 1
    state.data["tg_trade"] = used
    log.info("owner command: trade card")
    return tradecard.request(syms[0], state, now)


def dispatch(workflow: str, inputs: dict) -> tuple[bool, str]:
    """Start a workflow of this repository (needs GITHUB_TOKEN with actions: write, set by the workflow)."""
    token, repo = os.environ.get("GITHUB_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
    if not token or not repo:
        return False, "this only works on GitHub (no workflow token here)"
    try:
        r = http().post(f"https://api.github.com/repos/{repo}/actions/workflows/{workflow}/dispatches",
                        json={"ref": "main", "inputs": inputs}, timeout=20,
                        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                                 "X-GitHub-Api-Version": "2022-11-28"})
        return (r.status_code == 204), f"GitHub answered {r.status_code}"
    except Exception as e:  # noqa: BLE001
        return False, type(e).__name__


def status(state, now: datetime) -> str:
    """Short live health line set for /status."""
    from . import editor
    day = f"{now:%Y-%m-%d}"
    st = (state.data.get("stats") or {}).get(day, {})
    start = now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    posted = [p for p in state.data.get("posted", []) if p.get("ts", 0) >= start]
    news = sum(1 for p in posted if p.get("kind") == "news")
    briefs = [k for k, v in (state.data.get("briefs") or {}).items() if v == day]
    down = [k for k, v in (state.data.get("health") or {}).items() if v >= 3]
    comp = list(state.data.get("comp_errors") or {})
    lines = [f"<b>Status</b> · {now:%a %d %b %H:%M} PKT",
             f"Loop running: yes ({st.get('runs', 0)} passes today, {st.get('msgs', 0)} messages sent)",
             f"Main channel today: {news} news posts, {len(posted) - news} data cards"
             + (f"; briefs: {', '.join(sorted(briefs))}" if briefs else ""),
             f"KSE-100 last close {state.snap('kse_last_close') or 'n/a'} ({state.snap('kse_session_date') or 'n/a'})",
             f"AI: {esc(state.snap('ai_status') or 'not checked')}, {(state.data.get('ai_usage') or {}).get(day, 0)} "
             "requests today",
             "Sources: " + ("all healthy" if not down else "DOWN: " + esc(", ".join(down))),
             "Components: " + ("OK" if not comp else "failing: " + esc(", ".join(comp)))]
    if ed := editor.day_summary(state, start):
        lines.append(ed)
    try:
        from . import lease
        if bl := lease.backup_line():
            lines.append(esc(bl))
    except Exception:  # noqa: BLE001  status must still answer
        pass
    return "\n".join(lines)


def levels(now: datetime) -> str:
    """Last night's Research Lab levels (buy zone, fails-below line, targets; sell zone for warnings) with the
    live price and where it stands now. Read from the Lab's report (restored read-only by the news workflow)."""
    from . import levelwatch
    from .sources import scs
    rep = levelwatch._report()
    items = rep.get("items") or []
    if not items:
        return "No Research Lab levels yet (the evening run saves them after the close)."
    px, src = levelwatch.live_prices(scs.kse100_view_cached(), {it["sym"] for it in items})
    if now.weekday() > 4 or not (9, 15) <= (now.hour, now.minute) <= (16, 45):
        src = "last traded prices, market closed"
    f2 = lambda x: f"{x:,.2f}" if x else "n/a"  # noqa: E731
    out = [f"<b>Levels</b> from the research after the close of {esc(rep.get('session', '?'))} ({esc(src)})"]
    for it in items[:14]:
        p = px.get(it["sym"]) or it.get("close")
        now_s = f"Rs {p:,.2f}" if p else "no price"
        label = esc((it.get("label") or "").lower())
        if it.get("side") == "sell":
            sz, ex = it.get("sell_zone") or [None, None], it.get("exit")
            out.append(f"<b>{esc(it['sym'])}</b> {now_s} · {label} · sell zone {f2(sz[0])}-{f2(sz[1])}, "
                       f"support {f2(ex)}")
            continue
        z, risk, r1 = it.get("zone") or [None, None], it.get("risk"), it.get("r1")
        where = ""
        if p and risk and p < risk:
            where = " (below the fails-below line)"
        elif p and z[0] and z[1] and z[0] <= p <= z[1]:
            where = " (in the buy zone)"
        elif p and r1 and p >= r1:
            where = " (at or above target 1)"
        out.append(f"<b>{esc(it['sym'])}</b> {now_s}{where} · {label} · buy zone {f2(z[0])}-{f2(z[1])}, "
                   f"fails below {f2(risk)}, targets {f2(r1)} / {f2(it.get('r2'))}")
    out.append("<i>Zones and targets are chart levels (not tested); the setup comes from tested signals. "
               "Not investment advice.</i>")
    return "\n".join(out)
