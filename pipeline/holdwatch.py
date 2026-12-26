"""News watch on the owner's own holdings (Umer, 5 Dec 2026; built on newsrisk.py, the trade-card news check).

Holdings = the last portfolio sent with /portfolio (state/lab/portfolio.enc, encrypted with the bot token; the
news loop restores the Lab cache read only). For every holding: company and sector news of the last 7 days
(newsrisk.check: Google News, tone rules, peers' own news dropped), board meetings and ex-dates in the next 7 days.

  Morning (first check from `hold_watch.morning`, weekdays; 11:00 at weekends): one summary to the bot chat:
    fresh negative news per holding, coming events, and how many holdings had any news.
  During the day (every `every_minutes`, weekdays until 17:30): only NEW negative items, at once.
  /holdings in the bot chat: the summary now.

PRIVACY: the repository's Actions logs are public, so every log line written during a check has the holdings'
symbols and names masked (pf._Mask), and what was seen is kept in the sealed state key 'hold_watch'.
Nothing here is advice: it says what was published, with the source.
"""
from __future__ import annotations

import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

from .common import count, esc, log

KEEP_DAYS = 10
_CACHE: dict = {"mtime": None, "syms": []}


def holdings() -> list[str]:
    """Symbols of the saved portfolio ([] when none or it cannot be read; never logged)."""
    from . import pf
    from .pf import holdings as ph
    try:
        m = pf.SAVED.stat().st_mtime
    except OSError:
        return []
    if _CACHE["mtime"] != m:
        try:
            hold = ph.parse(pf.decrypt(pf.SAVED.read_text(encoding="utf-8")))[0]
            _CACHE.update(mtime=m, syms=sorted({h["sym"] for h in hold if h.get("sym") and h["sym"] != "CASH"}))
        except Exception as e:  # noqa: BLE001
            log.warning("holdings watch: saved portfolio could not be read (%s)", type(e).__name__)
            _CACHE.update(mtime=m, syms=[])
    return list(_CACHE["syms"])


def _events(syms: list[str], now: datetime) -> dict[str, list[str]]:
    from .sources import scs
    out: dict[str, list[str]] = {}
    end = (now + timedelta(days=7)).date()
    try:
        for r in scs.board_meetings():
            s, d = r.get("company_code"), r.get("date")
            if s in syms and d and now.date() <= d.date() <= end:
                out.setdefault(s, []).append(f"board meeting {d:%a %d %b}" + (f" ({r['bm_time']})" if r.get("bm_time") else ""))
    except Exception:  # noqa: BLE001
        log.warning("holdings watch: board meetings unavailable")
    try:
        for r in scs.book_closures():
            s, d = r.get("company_code"), r.get("date")
            if s in syms and d and now.date() <= d.date() <= end:
                what = ", ".join(x for x in (f"dividend {r['bm_dividend']}" if r.get("bm_dividend") else "",
                                             f"bonus {r['bm_bonus']}" if r.get("bm_bonus") else "",
                                             f"right {r['bm_right_per']}" if r.get("bm_right_per") else "") if x)
                out.setdefault(s, []).append(f"ex-date {d:%a %d %b}" + (f" ({what})" if what else ""))
    except Exception:  # noqa: BLE001
        log.warning("holdings watch: ex-dates unavailable")
    return out


def _key(sym: str, it: dict) -> str:
    return f"{sym}|{re.sub(r'[^a-z0-9]', '', it['title'].lower())[:60]}"


def scan(syms: list[str], now: datetime, check=None) -> dict[str, dict]:
    """newsrisk.check for every holding (4 at a time). check = stand-in for tests."""
    from . import newsrisk
    from .tradecard import _name

    def one(sym: str):
        try:
            sector, peers = newsrisk.sector_of(sym)
            return sym, (check or newsrisk.check)(sym, _name(sym), sector, peers, today=f"{now:%Y-%m-%d}")
        except Exception:  # noqa: BLE001
            log.warning("holdings watch: news check failed for one holding")
            return sym, {"items": [], "negative": [], "risk": False}
    with ThreadPoolExecutor(max_workers=4) as ex:
        return dict(ex.map(one, syms))


def _masked(syms: list[str]):
    from .pf import _Mask
    from .tradecard import _name
    words = list(syms)
    for s in syms:  # company names too (a failed search logs its query)
        try:
            n = _name(s)
            if n and n != s:
                words.append(n)
        except Exception:  # noqa: BLE001
            pass
    return _Mask(words)


def check(now: datetime, state, cfg: dict, force: bool = False) -> str | None:
    """The message to send now (morning summary, new negative items) or None."""
    hw = cfg.get("hold_watch") or {}
    if not hw.get("enabled", True):
        return None
    st = state.data.setdefault("hold_watch", {})
    day = f"{now:%Y-%m-%d}"
    weekday = now.weekday() < 5
    hm = (now.hour, now.minute)
    mh, mm = (int(x) for x in str(hw.get("morning", "08:15")).split(":"))
    morning = st.get("morning") != day and (hm >= ((mh, mm) if weekday else (11, 0)))
    every = int(hw.get("every_minutes", 30)) * 60
    intraday = weekday and (mh, mm) <= hm <= (17, 30) and now.timestamp() - st.get("last", 0) >= every
    if not (force or morning or intraday):
        return None
    # the /myportfolio list is the one kept up to date; an old /portfolio review only when there is none
    syms = sorted(state.data.get("my_pos") or {}) or holdings()
    if not syms:
        if force:
            return "Holdings watch: no saved portfolio yet. Send /myportfolio with your holdings first."
        return None
    mask = _masked(syms)
    handlers = logging.getLogger().handlers
    for h in handlers:
        h.addFilter(mask)
    try:
        res = scan(syms, now)
        events = _events(syms, now) if (force or morning) else {}
    finally:
        for h in handlers:
            h.removeFilter(mask)
    st["last"] = now.timestamp()
    seen = st.setdefault("seen", {})
    new = [(s, it) for s in syms for it in res.get(s, {}).get("negative", []) if _key(s, it) not in seen]
    for s, it in new:
        seen[_key(s, it)] = now.timestamp()
    cut = now.timestamp() - KEEP_DAYS * 86400
    st["seen"] = {k: v for k, v in seen.items() if v >= cut}
    if force or morning:
        st["morning"] = day if morning else st.get("morning")
        return summary(syms, res, events, new, now)
    if new:
        return alert(new, now)
    return None


def _neg_line(sym: str, it: dict, room: int = 140) -> str:
    from . import newsrisk
    return f"<b>{esc(sym)}</b> ({'sector' if it['scope'] == 'sector' else 'company'}): {esc(newsrisk.line(it, room))}"


def alert(new: list[tuple[str, dict]], now: datetime) -> str:
    lines = [f"<b>Your holdings: fresh negative news</b> ({now:%H:%M})"] + [_neg_line(s, it) for s, it in new[:8]]
    if len(new) > 8:
        lines.append(f"and {len(new) - 8} more")
    lines += ["", "<i>Found by word rules in published headlines; read the article before acting. "
                  "Information only, not investment advice.</i>"]
    return "\n".join(lines)


def summary(syms: list[str], res: dict[str, dict], events: dict[str, list[str]], new: list, now: datetime) -> str:
    from . import newsrisk
    neg = [(s, it) for s in syms for it in res.get(s, {}).get("negative", [])[:2]]
    newk = {_key(s, it) for s, it in new}
    lines = [f"<b>Your holdings this morning</b> ({count(len(syms), "stock")}, news of the last 7 days)"]
    if neg:
        lines.append("")
        lines.append("<b>Negative news</b>")
        lines += [_neg_line(s, it) + (" <b>(new)</b>" if _key(s, it) in newk else "") for s, it in neg[:10]]
    else:
        lines.append("No negative company or sector news found for your holdings.")
    if events:
        lines += ["", "<b>Coming up (7 days)</b>"]
        lines += [f"<b>{esc(s)}</b>: {esc('; '.join(v))}" for s, v in sorted(events.items())]
    other = [(s, r["items"]) for s, r in res.items() if r.get("items")
             and any(i not in r.get("negative", []) for i in r["items"])]
    if other:
        lines += ["", "<b>Other news</b>"]
        for s, items in other[:6]:
            it = next(i for i in items if i not in res[s].get("negative", []))
            lines.append(f"<b>{esc(s)}</b>{' (sector)' if it['scope'] == 'sector' else ''}: "
                         f"{esc(newsrisk.line(it, 110))}")
    quiet = [s for s in syms if not res.get(s, {}).get("items") and s not in events]
    if quiet:
        lines += ["", f"Nothing found for: {esc(', '.join(quiet))}"]
    lines += ["", "<i>From published headlines (word rules, not AI). Information only, not investment advice.</i>"]
    return "\n".join(lines)
