"""Your private portfolio with your own plan (Umer, 17 Dec 2026: "add my portfolio, remember prices and everything,
special updates: what to do, when to sell, buy, what to watch; runs in the background, tell me on Telegram").

Send it once in the bot chat, one stock per line (replaces the saved list; stocks left out are dropped):

  /myportfolio
  FFC 100 @ 500 sell 600 650 stop 470 monthly
  BOP 900 @ 30 sell 33 36 40 add 28 26 stop 25
  OGDC 200 @ 300 sell 340 360

  sell a b c   your sell levels: the shares are split evenly over them (a third each for three levels)
  add x y      prices where you buy another step (optional)
  stop z       exit line on a CLOSE below z; 'monthly' = only a month-end close counts (trend rule)
  Lines without levels are still tracked: the system's own dividend / peak / 200-day levels apply (positions.py).

Messages (bot chat only, once each):
  in the session: a sell level reached (how many shares), a buy step reached, trading under the exit line
  (counts on the close); after the close: closed under the exit line = EXIT
  every trading day after the close (from 16:45): one report = value, today, gain, each stock vs its next level,
  what to do tomorrow (levels within 2-3%, board meetings, ex-dates); Fridays add the sector mix.
  /myportfolio alone shows the saved list; /myreport sends the report now.
  ex-date check (17 Dec 2026): a cash dividend going ex within 7 days -> one message: SELL before the ex-date when
  the price is already at your next sell level (or the system's 12.5x / last-year-peak level, dividend not raised),
  else HOLD and take the dividend; a SELL gets a last-day reminder the session before. Tested: the ex-date close
  falls only ~0.89x the dividend, and selling before to buy back the dip lost money on average (docs/dividend-swing.md).
  one dividend of 10%+ of the price (27 Dec 2026): sell the session before the ex-date, reminder that day, and a
  buy-back reminder 5 sessions after it with the price that still beats holding (state ex_swing, PRIVATE).
Stored in state my_pos (state.PRIVATE: sealed in the public state branch); log lines never name the stocks.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta

from .common import count, esc, in_window, log

CAP_SECTOR = 0.30   # banks were half the book on 17 Dec 2026: warn above this share in one sector

_LINE = re.compile(r"^([A-Z][A-Z0-9]{1,9})\s+([\d,]+(?:\.\d+)?)\s*(?:@|AT)\s*([\d,]+(?:\.\d+)?)(.*)$")


def _nums(s: str) -> list[float]:
    return [float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*(?:\.\d+)?", s)]


def parse_book(body: str) -> tuple[list[dict], list[str]]:
    """Lines 'SYM QTY @ PRICE [sell a b c] [add x y] [stop z [monthly]]' -> rows, problems."""
    rows, bad = [], []
    for raw in (body or "").splitlines():
        line = re.sub(r"\bRS\.?\s*", "", raw.strip().upper()).replace(" SHARES", "").replace(" SH ", " ")
        if not line or line.startswith("/"):
            continue
        m = _LINE.match(line)
        if not m:
            bad.append(raw.strip()[:40])
            continue
        sym, qty, px, rest = m.group(1), float(m.group(2).replace(",", "")), float(m.group(3).replace(",", "")), m.group(4)
        parts = dict.fromkeys(("SELL", "ADD", "STOP"), "")
        for key, val in re.findall(r"\b(SELL|ADD|STOP)\b([^A-Z]*(?:MONTHLY)?)", rest):
            parts[key] += " " + val
        sells = sorted(_nums(parts["SELL"]))
        adds = sorted(_nums(parts["ADD"]), reverse=True)
        stop = (_nums(parts["STOP"]) or [None])[0]
        if qty <= 0 or px <= 0 or any(s <= 0 for s in sells + adds):
            bad.append(raw.strip()[:40])
            continue
        rows.append({"sym": sym, "qty": qty, "px": px, "sells": sells, "adds": adds, "stop": stop,
                     "monthly": "MONTHLY" in rest})
    return rows, bad


def set_book(state, body: str, now: datetime) -> str:
    rows, bad = parse_book(body)
    if not rows:
        return (HOW + ("\n\nI could not read: " + esc("; ".join(bad[:4])) if bad else ""))
    pos = state.data.setdefault("my_pos", {})
    old = dict(pos)
    pos.clear()
    for r in rows:
        prev = old.get(r["sym"]) or {}
        same = prev.get("qty") == r["qty"] and prev.get("px") == r["px"] and prev.get("sells") == r["sells"]
        pos[r["sym"]] = {"d": prev.get("d") or f"{now:%Y-%m-%d}", "qty": r["qty"], "px": r["px"], "src": "myportfolio",
                         "eng": prev.get("eng"), "d12": prev.get("d12"), "sells": r["sells"], "adds": r["adds"],
                         "stop": r["stop"], "monthly": r["monthly"], "done": prev.get("done", []) if same else []}
    log.info("owner command: portfolio saved (%d stocks)", len(rows))
    cost = sum(r["qty"] * r["px"] for r in rows)
    L = [f"<b>Saved: {count(len(rows), 'stock')}, cost Rs {cost:,.0f}</b>"]
    L += [esc(_plan_line(s, p)) for s, p in sorted(pos.items(), key=lambda kv: -kv[1]["qty"] * kv[1]["px"])]
    if bad:
        L.append("Skipped (could not read): " + esc("; ".join(bad[:4])))
    L.append("From now on I tell you: a sell, buy or exit level reached; every announcement and result of these companies; a move of 4% "
             "or more; bad news; a dividend coming; when to sell half and buy back lower. Report after every close, week against the KSE-100 on Fridays.")
    return "\n".join(L)


HOW = ("Send your portfolio like this, one stock per line:\n/myportfolio\nFFC 100 @ 500 sell 600 650 stop 470 monthly\n"
       "BOP 900 @ 30 sell 33 36 40 add 28 26 stop 25\n"
       "sell = your sell levels (shares split evenly), add = buy-more steps, stop = exit on a close below "
       "('monthly' = month-end close only). Levels are optional.")


def _plan_line(s: str, p: dict) -> str:
    out = f"{s}: {p['qty']:,.0f} @ {p['px']:,.2f}"
    left = [x for i, x in enumerate(p.get("sells") or []) if i not in (p.get("done") or [])]
    if left:
        out += f"; sell {_share(p)} sh at " + ", ".join(f"{x:,.2f}" for x in left)
    if p.get("adds"):
        out += "; add at " + ", ".join(f"{x:,.2f}" for x in p["adds"])
    if p.get("stop"):
        out += f"; exit on a {'month-end ' if p.get('monthly') else ''}close below {p['stop']:,.2f}"
    return out


def _share(p: dict) -> int:
    n = len(p.get("sells") or []) or 1
    return max(1, round(p["qty"] / n))


def book_text(state) -> str:
    pos = state.data.get("my_pos") or {}
    if not pos:
        return HOW
    return "<b>Your saved portfolio</b>\n" + "\n".join(esc(_plan_line(s, p)) for s, p in sorted(pos.items()))


# ---------------------------------------------------------------- live checks
def events(sym: str, p: dict, price: float, after_close: bool, month_end: bool) -> list[tuple[str, str]]:
    """Plan events for one stock at this price: [(key, text)]. Pure (self-tested)."""
    out: list[tuple[str, str]] = []
    if not price:
        return out
    done = p.get("done") or []
    for i, lv in enumerate(p.get("sells") or []):
        if i not in done and price >= lv * 0.99:
            gain = (lv / p["px"] - 1) if p.get("px") else 0
            out.append((f"sell{i}:{lv:g}", f"SELL about {_share(p):,} shares: your level Rs {lv:,.2f} reached "
                        f"({gain:+.1%} on your Rs {p['px']:,.2f}). Send /sold {sym} {_share(p)} @ price after selling."))
    for i, lv in enumerate(p.get("adds") or []):
        if price <= lv * 1.01:
            out.append((f"add{i}:{lv:g}", f"buy step reached: your add level Rs {lv:,.2f}. Buy only if the reason still "
                        "holds (no bad news, dividend not cut), then send /bought with the new total."))
    st = p.get("stop")
    if st and price < st:
        if after_close and (month_end or not p.get("monthly")):
            out.append((f"exit:{st:g}", f"EXIT: closed at Rs {price:,.2f}, under your exit line Rs {st:,.2f}"
                        + (" at the month end" if p.get("monthly") else "") + ". Sell at the next open."))
        elif not after_close and not p.get("monthly"):
            out.append((f"under:{st:g}", f"trading under your exit line Rs {st:,.2f}. It counts only on the close: "
                        "watch the last hour."))
    return out


def check(now: datetime, state, cfg: dict, view: list[dict] | None) -> str | None:
    if not (cfg.get("my_portfolio") or {}).get("enabled", True):
        return None
    pos = {s: p for s, p in (state.data.get("my_pos") or {}).items() if p.get("src") == "myportfolio"}
    if not pos or now.weekday() > 4 or not view:
        return None
    from . import watchers
    session = in_window(now, "09:32", "15:35") and watchers.trading_started(now, view)
    after = in_window(now, "15:40", "18:30") and watchers.view_session(view, state, now) == "today"
    if not (session or after):
        return None
    from .levelwatch import live_prices
    from .moneysys import month_end_session
    px, _ = live_prices(view, set(pos))
    me = month_end_session(now.date())
    done = state.data.setdefault("pos_alerts", {})
    day = f"{now:%Y-%m-%d}"
    lines = []
    for s, p in sorted(pos.items()):
        for key, txt in events(s, p, px.get(s), after, me):
            k = f"mp:{s}:{key}" + (f":{day}" if key.startswith(("under", "exit")) else "")
            if k in done:
                continue
            done[k] = now.timestamp()
            if key.startswith("sell"):
                p.setdefault("done", []).append(int(key[4:].split(":")[0]))
            lines.append(f"<b>{esc(s)}</b> Rs {px[s]:,.2f}: {esc(txt)}")
    if not lines:
        return None
    log.info("my portfolio: %d alerts", len(lines))
    return "<b>Your portfolio: action</b>\n" + "\n".join(lines) + "\n<i>Your own plan. Private. Not investment advice.</i>"


# ---------------------------------------------------------------- daily report after the close
def _sectors() -> dict[str, str]:
    try:
        from .sources import scs
        return {r["company_code"]: (r.get("sector_name") or "").title() for r in scs.daily_activity()
                if r.get("company_code")}
    except Exception:  # noqa: BLE001
        return {}


def _events_soon(syms: list[str], now: datetime) -> dict[str, list[str]]:
    try:
        from .holdwatch import _events
        return _events(syms, now)
    except Exception:  # noqa: BLE001
        return {}


def report(now: datetime, state, cfg: dict, view: list[dict] | None, force: bool = False) -> str | None:
    """Once every trading day after the close (and on /myreport)."""
    mc = cfg.get("my_portfolio") or {}
    if not mc.get("enabled", True):
        return None
    pos = state.data.get("my_pos") or {}
    if not pos:
        return HOW if force else None
    st = state.data.setdefault("my_report", {})
    day = f"{now:%Y-%m-%d}"
    if not force:
        if now.weekday() > 4 or st.get("d") == day or not in_window(now, str(mc.get("report_at", "16:45")), "21:00"):
            return None
        from . import watchers
        if not view or watchers.view_session(view, state, now) != "today":
            return None   # a holiday or the index view is not today's yet
    from .levelwatch import live_prices
    px, _ = live_prices(view or [], set(pos))
    prev = {r["company_code"]: r.get("LDCP") for r in view or [] if r.get("company_code")}
    from . import watchers as _w
    word = "today" if view and _w.view_session(view, state, now) == "today" else "last session"
    miss = [s for s in pos if not px.get(s)]
    if miss:  # small caps outside market hours: the last close from the all-stock table (they were valued at cost)
        try:
            from .sources import scs
            for r in scs.daily_activity():
                c0 = (r.get("company_code") or "").strip()
                if c0 in miss and r.get("trading_close"):
                    px[c0] = r["trading_close"]
                    if word != "today" and r.get("trading_change") is not None:
                        prev.setdefault(c0, r["trading_close"] - r["trading_change"])
        except Exception as e:  # noqa: BLE001
            log.warning("portfolio report: last closes not read (%s)", type(e).__name__)
    secs = _sectors()
    if not force:
        st["d"] = day
    cost = val = today = 0.0
    rows, todo = [], []
    try:
        from . import callwatch
        checks = (callwatch.load() or {}).get("levels") or {}
    except Exception:  # noqa: BLE001
        checks = {}
    was0 = set(st.get("k0") or [])
    now0 = {s for s in pos if (checks.get(s) or {}).get("k") == 0}
    soon = _events_soon(sorted(pos), now)
    for s, p in sorted(pos.items(), key=lambda kv: -(kv[1].get("qty") or 0) * (kv[1].get("px") or 0)):
        q, ent, c = p.get("qty") or 0, p.get("px"), px.get(s)
        if not (q and ent):
            rows.append(f"{esc(s)}: no quantity or price saved")
            continue
        cost += q * ent
        if not c:
            rows.append(f"{esc(s)}: no price now ({q:,.0f} @ {ent:,.2f})")
            val += q * ent
            continue
        val += q * c
        d = f", {word} {c / prev[s] - 1:+.1%}" if prev.get(s) else ""
        if prev.get(s):
            today += q * (c - prev[s])
        if s in miss and word == "today":
            d = " (last close)"
        line = f"<b>{esc(s)}</b> {c:,.2f}{d}, {c / ent - 1:+.1%} (Rs {q * (c - ent):+,.0f})"
        left = [x for i, x in enumerate(p.get("sells") or []) if i not in (p.get("done") or [])]
        nxt = min((x for x in left if x > c), default=None)
        if nxt:
            line += f"; next sell {nxt:,.2f} ({nxt / c - 1:+.1%})"
            if nxt / c - 1 <= 0.02:
                todo.append(f"{esc(s)} is {nxt / c - 1:.1%} from your sell level {nxt:,.2f}: have the order ready")
        stp = p.get("stop")
        if stp:
            line += f"; exit line {stp:,.2f} ({stp / c - 1:+.1%})"
            if c / stp - 1 <= 0.03:
                todo.append(f"{esc(s)} is within {c / stp - 1:.1%} of your exit line {stp:,.2f}"
                            + (" (month-end close counts)" if p.get("monthly") else " (a close below = sell)"))
        add = max((x for x in p.get("adds") or [] if x < c), default=None)
        if add and c / add - 1 <= 0.02:
            todo.append(f"{esc(s)} is near your buy step {add:,.2f}")
        k = (checks.get(s) or {}).get("k")
        if k is not None:
            line += f"; {k} of 6 checks"
            if k == 0 and (s not in was0 or now.weekday() == 4 or force):
                todo.append(f"{esc(s)} passes 0 of our 6 checks: in the test such stocks made money only 42% of the time over the next "
                            "3 months. Check that your reason to hold still stands")
        rows.append(line)
        for e in soon.get(s, []):
            todo.append(f"{esc(s)}: {esc(e)}")
    if not force:
        st["k0"] = sorted(now0)
    head = (f"<b>Your portfolio</b> · {now:%a %d %b}\nValue Rs {val:,.0f}, cost Rs {cost:,.0f}, "
            f"{(val / cost - 1) if cost else 0:+.1%} (Rs {val - cost:+,.0f})")
    if today:
        k = next((r for r in view or [] if r.get("CurrentIndex")), None)
        kse = (k["CurrentIndex"] / k["PreIndex"] - 1) if k and k.get("PreIndex") else None
        if not force and word == "today" and kse is not None:
            from . import mywatch
            mywatch.record_day(state, day, today / max(val - today, 1), kse)
        head += f"\n{word.capitalize()} Rs {today:+,.0f} ({today / max(val - today, 1):+.1%})" + (f", KSE-100 {kse:+.1%}" if kse is not None else "")
    out = [head, ""] + rows
    out += ["", "<b>What to do</b>"] + (todo or ["Nothing today: hold. You get a message the moment a level is reached."])
    if now.weekday() == 4 or force:
        mix: dict[str, float] = {}
        for s, p in pos.items():
            mix[secs.get(s) or "Other"] = mix.get(secs.get(s) or "Other", 0) + (p.get("qty") or 0) * (px.get(s) or p.get("px") or 0)
        tot = sum(mix.values()) or 1
        top = sorted(mix.items(), key=lambda kv: -kv[1])
        from . import mywatch
        sc = mywatch.score_lines(state, now)
        if sc:
            out += ["", "<b>Against the market</b>"] + [esc(x) for x in sc]
        ol = mywatch.order_lines(pos, checks)
        if ol:
            out += ["", "<b>If you need cash, sell in this order</b>"] + [esc(x) for x in ol]
        out += ["", "<b>Mix</b> " + ", ".join(f"{esc(k)} {v / tot:.0%}" for k, v in top[:5])]
        over = [f"{k} {v / tot:.0%}" for k, v in top if v / tot > CAP_SECTOR]
        if over:
            out.append(esc(f"Too much in one sector: {', '.join(over)} (keep each under {CAP_SECTOR:.0%}). "
                           "Put new money elsewhere."))
    out.append("<i>Private. Your own plan; not investment advice.</i>")
    log.info("my portfolio: daily report sent")
    return "\n".join(out)


# ---------------------------------------------------------------- ex-date check (keep the dividend or sell first?)
BIG_DIV = 0.10    # one dividend of 10%+ of the price: selling the day before the ex-date and buying back 5 sessions after it beat
#                   holding by +1.5% after taxes and costs (63% of 103 cases 2011-26, research/cycle_claim); smaller ones did not
BACK_AFTER = 5    # sessions after the ex-date; after 10 the gain was +0.6%
EX_DROP = 0.89   # ex-date close fell 0.89x the dividend on average (862 KSE-100 ex-dates 2012-26, dividend study)


def _div_pct(v) -> float | None:
    m = re.search(r"([\d.]+)\s*%", str(v or ""))
    return float(m.group(1)) if m else None


def _trading_day(d) -> bool:
    from . import marketcal
    return d.weekday() < 5 and not marketcal.holiday(d)


def _step(d, n: int):
    """The n-th trading day after (n > 0) or before (n < 0) d."""
    k = 1 if n > 0 else -1
    while n:
        d += timedelta(days=k)
        if _trading_day(d):
            n -= k
    return d


def back_limit(cum: float, div_rs: float) -> float:
    """Highest buy-back price that still beats holding, for a filer in profit: 15% CGT on the extra sale price against
    15% dividend tax, 0.4% trading cost for the sale and the buy-back."""
    return cum - div_rs - cum * 0.004 / 0.85


def swing_back(now: datetime, state, view: list[dict] | None) -> str | None:
    """The buy-back reminder, from 14:00 on the 5th session after the ex-date (or the next trading day)."""
    book = state.data.get("ex_swing") or {}
    if not book or not _trading_day(now.date()):
        return None
    from .levelwatch import live_prices
    lines = []
    for s, e in sorted(book.items()):
        due = _step(datetime.strptime(e["ex"], "%Y-%m-%d").date(), BACK_AFTER)
        if now.date() < due or (now.date() == due and not in_window(now, "14:00", "17:30")):
            continue
        price = None
        try:
            price = live_prices(view or [], {s})[0].get(s)
        except Exception:  # noqa: BLE001
            pass
        lim = back_limit(e["cum"], e["div"])
        txt = f"if you sold it before the ex-date, buy it back today. The swing beats holding below about Rs {lim:,.2f}"
        if price:
            txt += f"; now Rs {price:,.2f}" + (": it worked." if price < lim else
                   ": it did not work this time. If you still want to own it, buy back anyway; do not wait for a lower price.")
        lines.append(f"<b>{esc(s)}</b>: {esc(txt)}" + ("" if (txt.endswith(".")) else "."))
        book.pop(s)
    if not lines:
        return None
    log.info("my portfolio: %d buy-back reminders", len(lines))
    return ("<b>Your portfolio: buy back after the dividend</b>\n" + "\n".join(lines)
            + "\nThen send /bought with the new shares and price.\n<i>Private. Not investment advice.</i>")


def ex_advice(sym: str, p: dict, lv: dict | None, price: float, div_rs: float, exd: datetime) -> tuple[str, str]:
    """('sell' | 'swing' | 'hold', text) for one holding with a cash ex-date coming. Pure (self-tested)."""
    lv = lv or {}
    left = [x for i, x in enumerate(p.get("sells") or []) if i not in (p.get("done") or [])]
    level, why = None, ""
    if left:
        level, why = min(left), "your next sell level"
    else:
        cands = []
        if lv.get("anchor"):
            cands.append((lv["anchor"], "12.5x the dividend (yield 8%)"))
        if lv.get("hi") and not lv.get("raised"):
            cands.append((lv["hi"] * 0.98, "last year's peak, dividend not raised"))
        if cands:
            level, why = min(cands)
    head = (f"cash dividend Rs {div_rs:,.2f} a share, ex-date {exd:%a %d %b} (own it at the close of the session before "
            f"to receive it); the price usually falls about Rs {div_rs * EX_DROP:,.2f} that day.")
    if level and price >= level * 0.99:
        n = _share(p) if left else max(1, round((p.get("qty") or 0) / 3)) if p.get("qty") else None
        return "sell", (f"SELL before the ex-date{f' (about {n:,} shares)' if n else ''}: Rs {price:,.2f} is already at "
                        f"{why} (Rs {level:,.2f}). Selling now banks more than the dividend. " + head)
    if price and div_rs / price >= BIG_DIV:
        return "swing", (f"BIG DIVIDEND ({div_rs / price:.0%} of the price): sell near the close of the session before the ex-date and buy "
                         f"back {BACK_AFTER} trading days after it, if the price is under about Rs {back_limit(price, div_rs):,.2f} by then. In our test this beat "
                         "holding by 1.5% after taxes and costs, in 63% of 103 cases, so it is a small bonus and not a sure thing. "
                         "Prefer no extra work? Hold and take the dividend. " + head)
    if lv.get("raised"):
        return "hold", "HOLD and take the dividend: the dividend was raised, so the value keeps rising. " + head
    gap = f" Rs {price:,.2f} is {level / price - 1:.1%} below {why} (Rs {level:,.2f})." if level else ""
    return "hold", ("HOLD and take the dividend:" + gap + " Selling before to buy back the dip lost money on average "
                    "in our tests. " + head)


def ex_check(now: datetime, state, cfg: dict, view: list[dict] | None, rows=None, faces=None) -> str | None:
    """Weekdays 09:00-17:30: holdings with a cash ex-date within 7 days. Once per stock and ex-date; a SELL gets a
    last-day reminder on the session before the ex-date. rows / faces = stand-ins for tests."""
    if not (cfg.get("my_portfolio") or {}).get("ex_check", True):
        return None
    pos = state.data.get("my_pos") or {}
    if now.weekday() > 4 or not in_window(now, "09:00", "17:30"):
        return None
    back = swing_back(now, state, view)      # also when the stock was sold and is no longer in the list
    if back or not pos:
        return back
    if rows is None:
        try:
            from .sources import scs
            rows = scs.book_closures()
        except Exception:  # noqa: BLE001
            log.warning("my portfolio: ex-dates unavailable")
            return None
    soon = {}
    for r in rows:
        s, d, pct = r.get("company_code"), r.get("date"), _div_pct(r.get("bm_dividend"))
        if s in pos and d and pct and 1 <= (d.date() - now.date()).days <= 7:
            soon[s] = (d, pct)
    if not soon:
        return None
    done = state.data.setdefault("pos_alerts", {})
    lvs = {}
    try:
        from . import callwatch
        lvs = (callwatch.load() or {}).get("levels") or {}
    except Exception:  # noqa: BLE001
        pass
    px = {}
    if view:
        try:
            from .levelwatch import live_prices
            px, _ = live_prices(view, set(soon))
        except Exception:  # noqa: BLE001
            px = {}
    lines = []
    for s, (d, pct) in sorted(soon.items()):
        key = f"mp:{s}:ex:{d:%Y-%m-%d}"
        last_day = now.date() >= _step(d.date(), -1) and now.date() < d.date()
        sw = (state.data.get("ex_swing") or {}).get(s)
        if sw and sw["ex"] == f"{d:%Y-%m-%d}" and now.date() < d.date() and px.get(s):
            sw["cum"] = px[s]     # the last price before the ex-date is the sale price of the swing
        if key in done and not (last_day and done.get(key + ":sell") and key + ":last" not in done):
            continue
        price = px.get(s) or (lvs.get(s) or {}).get("c") or (pos[s].get("px"))
        if faces is not None:
            face = faces.get(s, 10.0)
        else:
            face = 10.0
            try:
                from .sources import scs_deep
                face = float(((scs_deep.snapshot(s) or {}).get("values") or {}).get("facevalue") or 10.0)
            except Exception:  # noqa: BLE001
                pass
        div_rs = pct / 100 * face
        act, txt = ex_advice(s, pos[s], lvs.get(s), float(price), div_rs, d)
        if key in done:   # last-day reminder for a SELL
            done[key + ":last"] = now.timestamp()
            if act == "hold":
                continue
            txt = "LAST DAY to sell before the ex-date. " + txt
        else:
            done[key] = now.timestamp()
            if act == "swing" and now.date() < d.date():
                state.data.setdefault("ex_swing", {})[s] = {"ex": f"{d:%Y-%m-%d}", "cum": float(price), "div": div_rs}
            if act != "hold" and now.date() < d.date():
                done[key + ":sell"] = now.timestamp()
                if last_day:
                    done[key + ":last"] = now.timestamp()
                    txt = "LAST DAY to sell before the ex-date. " + txt
        lines.append(f"<b>{esc(s)}</b>: {esc(txt)}")
    if not lines:
        return None
    log.info("my portfolio: %d ex-date notes", len(lines))
    return "<b>Your portfolio: dividend coming</b>\n" + "\n".join(lines) + \
        "\n<i>Your own plan. Private. Not investment advice.</i>"
