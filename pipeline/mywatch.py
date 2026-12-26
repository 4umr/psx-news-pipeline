"""Everything that happens at the companies you own (Umer, 27 Dec 2026: "set my portfolio related things and monitoring
system and announcements and everything"). Private, bot chat. Works on the /myportfolio list (state my_pos).

  filings   every new PSX announcement of a holding, within minutes: results, material information, board meetings,
            insider dealings, dividends. Routine notices (unclaimed dividend, change of address...) are dropped.
  results   the figures when a holding reports: EPS vs a year ago, payout, and what it means for holding it.
  moves     a holding up or down `my_portfolio.move_pct` (4%) in the session, once per step, with the public reason, the
            rupees it means and the KSE-100 beside it.
  record    each day's change of the whole book and the KSE-100, so the Friday report can say who won the week. Built from
            daily changes, so buying or selling shares does not distort it.
Sell levels, exit lines, dividends and the daily report: myportfolio.py. News and coming events: holdwatch.py.

PRIVACY: Actions logs are public, so holdings are masked in every log line (`masked`); state key my_watch is sealed.
"""
from __future__ import annotations

import contextlib
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from .common import esc, in_window, log

INSIDER = re.compile(r"disclosure of interest|transactions? in (the )?shares|(purchase|sale|sell|buy)\w* of shares|director'?s? (dealing|trading)", re.I)
FOOT = "\n<i>Private. Information only, not investment advice.</i>"


@contextlib.contextmanager
def masked(syms):
    from .pf import _Mask
    m = _Mask(sorted(syms))
    hs = list(logging.getLogger().handlers)
    for h in hs:
        h.addFilter(m)
    try:
        yield
    finally:
        for h in hs:
            h.removeFilter(m)


def _on(cfg: dict) -> dict | None:
    mc = cfg.get("my_portfolio") or {}
    return {"watch": True, **mc} if mc.get("enabled", True) and mc.get("watch", True) else None


def _st(state) -> dict:
    return state.data.setdefault("my_watch", {})


def _what(f: dict) -> str:
    """One plain line on what kind of notice this is."""
    from .watchers import RESULTS_FILING
    t = f["title"]
    if RESULTS_FILING.search(t):
        return "Results are out. I send the profit comparison as soon as the figures can be read."
    if INSIDER.search(t):
        return "A director or large holder traded the shares. Open the notice to see whether it was a buy or a sale."
    if f.get("kind") == "board" or re.search(r"board meeting", t, re.I):
        return "Board meeting notice. Results and any dividend are usually decided there."
    if re.search(r"dividend|book clos|entitlement|bonus|right (issue|shares)", t, re.I):
        return "About a payout or new shares. Check the date you must own the shares by."
    if "material" in t.lower():
        return "Material information: something that can move the price. Read it today."
    return "Company notice."


def filings(now, state, cfg: dict, fetch=None) -> str | None:
    """New announcements of your companies. The first look at a stock is silent (its old notices are only noted)."""
    mc = _on(cfg)
    pos = state.data.get("my_pos") or {}
    if not mc or not pos or now.weekday() > 4 or not in_window(now, "08:30", "20:30"):
        return None
    st = _st(state)
    if now.timestamp() - st.get("f_at", 0) < float(mc.get("filings_minutes", 5)) * 60 - 5:
        return None
    st["f_at"] = now.timestamp()
    from .sources import psx
    from .watchers import NOISE
    syms = sorted(pos)
    with ThreadPoolExecutor(max_workers=2) as ex:     # gentle: PSX drops the connection when asked too fast
        pages = [p for p in ex.map(fetch or psx.company, syms) if p]
    seen, known = st.setdefault("seen", {}), set(st.get("known") or [])
    since, lines = f"{now - timedelta(days=3):%Y-%m-%d}", []
    for p in pages:
        s = p["symbol"]
        for f in p.get("filings") or []:
            k = f"{s}:{f.get('url') or f['title']}"
            if k in seen:
                continue
            if f["date"] < since:          # old notices are never sent, so they need no memory
                continue
            seen[k] = now.timestamp()
            if s in known and not NOISE.search(f["title"]):
                lines.append(f"<b>{esc(s)}</b>: {esc(f['title'][:160])}\n{esc(_what(f))}" + (f"\n{esc(f['url'])}" if f.get("url") else ""))
        known.add(s)
    st["known"] = sorted(known & set(syms))
    st["seen"] = {k: v for k, v in seen.items() if v > now.timestamp() - 10 * 86400}
    if not lines:
        return None
    log.info("my watch: %d company notices", len(lines))
    return "<b>Your companies: new announcement</b>\n\n" + "\n\n".join(lines[:8]) + "\n" + FOOT


def verdict(a: dict) -> str:
    """What the result means for someone who holds the stock. Pure (self-tested)."""
    g = a.get("yoy_q") if a.get("yoy_q") is not None else a.get("yoy")
    if a.get("to_loss"):
        return "It turned to a loss. Your reason to hold is in doubt: read why before the next session, and respect your exit line."
    if a.get("turnaround"):
        return "Back to profit. Good for holding."
    q, ly = (a.get("eps_q"), a.get("eps_q_ly")) if a.get("annual") else (a.get("eps"), a.get("eps_ly"))
    if q is not None and ly is not None and q < 0 and ly < 0:
        return ("Still losing money, though less than a year ago." if q > ly else "Still losing money, and more than a year ago.") + \
            " Hold only if you know why it should turn, and respect your exit line."
    if g is None:
        return "No figure from a year ago to compare with. Read the notice."
    if g >= 0.20:
        return "Profit is clearly higher. Your reason to hold stands."
    if g >= 0:
        return "Profit is steady or a little higher. Nothing to change."
    if g > -0.20:
        return "Profit is lower than a year ago. Hold, but do not add until it grows again."
    return "Profit fell sharply. Check why before you hold on, do not add, and respect your exit line."


def results(now, state, cfg: dict, rows: list[dict], assess=None) -> str | None:
    pos = state.data.get("my_pos") or {}
    if not _on(cfg) or not pos or not rows:
        return None
    from . import earnings
    st = _st(state)
    done, lines = st.setdefault("res", {}), []
    for r in rows:
        s = (r.get("company_code") or "").strip()
        if s not in pos or not r.get("date") or r["date"] < now - timedelta(days=3):
            continue
        k = f"{s}:{r.get('bm_year')}:{r.get('bm_quarter_number')}"
        first = done.get(k)
        if first and first < 0:            # negative = sent
            continue
        a = None
        try:
            a = (assess or earnings.assess)(s, r.get("bm_quarter_number") or "")
        except Exception:  # noqa: BLE001
            log.warning("my watch: a result could not be compared yet")
        if not a and not first:
            done[k] = now.timestamp()
        if not a and now.timestamp() - done[k] < 1800:   # the history can lag the list by some minutes
            continue
        done[k] = -now.timestamp()
        div = "; ".join(x for x in (f"dividend {r['bm_dividend'].strip()} of face value" if (r.get("bm_dividend") or "").strip() else "",
                                    f"bonus {r['bm_bonus'].strip()}" if (r.get("bm_bonus") or "").strip() else "") if x)
        if a:
            e = earnings.eps_line(a)
            lines.append(f"<b>{esc(s)}</b> ({esc(a['label'])}): {esc(e[:1].upper() + e[1:])}" + (f"; {esc(div)}" if div else "") + f".\n{esc(verdict(a))}")
        else:
            lines.append(f"<b>{esc(s)}</b>: EPS {esc(str(r.get('bm_eps_quarter') or 'see the notice'))}" + (f"; {esc(div)}" if div else "") + ".")
    st["res"] = {k: v for k, v in done.items() if abs(v) > now.timestamp() - 40 * 86400}
    if not lines:
        return None
    log.info("my watch: %d results", len(lines))
    return "<b>Your companies: results</b>\n\n" + "\n\n".join(lines) + "\n" + FOOT


def _index(view: list[dict]) -> float | None:
    k = next((r for r in view or [] if r.get("CurrentIndex") and r.get("PreIndex")), None)
    return k["CurrentIndex"] / k["PreIndex"] - 1 if k else None


def moves(now, state, cfg: dict, view: list[dict] | None, reasons=None) -> str | None:
    mc = _on(cfg)
    pos = state.data.get("my_pos") or {}
    if not mc or not pos or not view or now.weekday() > 4 or not in_window(now, "09:35", "15:35"):
        return None
    from . import watchers
    if not watchers.trading_started(now, view) or watchers.view_session(view, state, now) != "today":
        return None
    from .levelwatch import live_prices
    from .sources import scs
    px, _ = live_prices(view, set(pos))
    prev = {r["company_code"]: r.get("LDCP") for r in view if r.get("company_code")}
    miss = [s for s in pos if px.get(s) and not prev.get(s)]
    if miss:
        try:
            for r in scs.live_activity(view, wide=True)[0]:
                if r.get("company_code") in miss and r.get("trading_close") and r.get("trading_change") is not None:
                    prev[r["company_code"]] = r["trading_close"] - r["trading_change"]
        except Exception:  # noqa: BLE001
            pass
    step, day, st = float(mc.get("move_pct", 4)) / 100, f"{now:%Y-%m-%d}", _st(state)
    if (st.get("mv") or {}).get("d") != day:
        st["mv"] = {"d": day, "s": {}}
    hit = []
    for s in sorted(pos):
        if not (px.get(s) and prev.get(s)):
            continue
        c = px[s] / prev[s] - 1
        n = int((abs(c) + 1e-9) / step) * (1 if c > 0 else -1)
        old = st["mv"]["s"].get(s, 0)
        if n and (abs(n) > abs(old) or n * old < 0):
            st["mv"]["s"][s] = n
            hit.append((s, c))
    if not hit:
        return None
    names = {r["company_code"]: r.get("company_name") or "" for r in view if r.get("company_code")}
    try:
        why = (reasons or watchers.move_reasons)([s for s, _ in hit], names, state, now)
    except Exception:  # noqa: BLE001
        why = {}
    k, lines = _index(view), []
    for s, c in hit:
        q = pos[s].get("qty") or 0
        rs = q * (px[s] - prev[s])
        line = f"<b>{esc(s)}</b> {c:+.1%} to Rs {px[s]:,.2f}" + (f" (Rs {rs:+,.0f} for you)" if q else "")
        r = why.get(s) or ""
        if r:
            line += "\n" + esc(r)
        elif k is not None and k * c > 0 and abs(k) >= 0.02:
            line += "\nNo company news found; the whole market is moving the same way."
        else:
            line += "\nNo company news found so far. Your levels still decide, not this move."
        lines.append(line)
    log.info("my watch: %d sharp moves", len(lines))
    return ("<b>Your holdings: sharp move</b>" + (f" (KSE-100 {k:+.1%})" if k is not None else "") + "\n\n" + "\n\n".join(lines) + "\n" + FOOT)


# ---------------------------------------------------------------- the book against the market
def record_day(state, day: str, ret: float, kse: float | None) -> None:
    h = _st(state).setdefault("hist", {})
    if kse is not None:
        h[day] = [round(ret, 5), round(kse, 5)]
    for k in sorted(h)[:-400]:
        del h[k]


def score(state, since: str) -> tuple[float, float, int] | None:
    """(book, KSE-100, sessions) from `since` on, daily changes compounded."""
    rows = [v for d, v in sorted((_st(state).get("hist") or {}).items()) if d >= since]
    if not rows:
        return None
    a = b = 1.0
    for x, y in rows:
        a *= 1 + x
        b *= 1 + y
    return a - 1, b - 1, len(rows)


def score_lines(state, now) -> list[str]:
    out = []
    w = score(state, f"{now - timedelta(days=now.weekday()):%Y-%m-%d}")
    t = score(state, "")
    for lab, x in (("This week", w), (f"Last {t[2]} sessions" if t else "", t if t and w and t[2] > w[2] else None)):
        if x:
            out.append(f"{lab}: you {x[0]:+.1%}, KSE-100 {x[1]:+.1%} ({'ahead' if x[0] > x[1] else 'behind'} by {abs(x[0] - x[1]) * 100:.1f} points)")
    return out
