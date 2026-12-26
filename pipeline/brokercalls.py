"""Broker track record: what a brokerage called before, and what the price did afterwards.

Sources (public research the brokers publish themselves, always credited):
  JS Global    daily "Technical Outlook" PDF (Karachi Stocks): two picks a day with two targets and a stop-loss,
               plus a strategy for about 12 stocks                                              -> kind 'pick' / 'view'
  AHL, IGI     recommendation tables (stock, price, target price for the year end, Buy / Hold / Sell) -> kind 'target'
  SCS          analysts' notes with a buy range, targets and a stop-loss                              -> kind 'pick'
  Any PDF      forwarded to the bot chat by the owner: the same tables, else Gemini reads the calls and every
               number must appear in the PDF                                                         -> 'pick' / 'target'

How a call is scored (nothing is estimated; a call that cannot be priced is left out and counted):
  pick    bought at the open of the first session after the note (JS notes are out before that day's open; other
          notes: the next session). Within 10 sessions: did the first target or the stop-loss trade first? A day that
          touched both counts as the stop (the order inside the day is unknown). Result after 5 and 20 sessions
          against the KSE-100 from the same open.
  view    the strategy table without targets: only its first day counts (a view repeated daily is one call).
  target  price on the report date against the target date (year end) or the latest close if earlier: target
          touched or not, change since the call, and against the KSE-100 over the same days.
Targets are adjusted for splits and bonus issues after the call; a target is a price, so touching it ignores
dividends, but every return and every comparison with the KSE-100 counts them (the index includes dividends too).

Files: pipeline/broker_calls.csv.gz = the history read from the archives (facts only); state/lab/broker_calls.csv = new
calls since (Lab cache + encrypted backup). Results are private (bot chat): naming a broker's record in public is the
owner's decision.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

import pandas as pd

from .common import ROOT, log

SEED = ROOT / "pipeline" / "broker_calls.csv.gz"
LIVE = ROOT / "state" / "lab" / "broker_calls.csv"
COLS = ["b", "d", "s", "call", "kind", "ref", "t1", "t2", "stop", "due", "src"]
NAMES = {"JS": "JS Global", "AHL": "Arif Habib (AHL)", "IGI": "IGI Finex", "SCS": "SCS Research", "AKD": "AKD Securities",
         "TOPLINE": "Topline", "NEXT": "Next Capital", "BMA": "BMA Capital", "TAURUS": "Taurus", "INSIGHT": "Insight",
         "KTRADE": "KTrade", "DARSON": "Darson", "SHERMAN": "Sherman", "FOUNDATION": "Foundation", "IIS": "Ismail Iqbal"}
_WORDS = {"JS": r"\bJS (?:Global|Research)|jsgcl|js\.com", "AHL": r"Arif Habib L|arifhabibltd|\bAHL\b", "IGI": r"IGI Finex|IGI Sec|igisec",
          "AKD": r"\bAKD\b|akdsl", "TOPLINE": r"Topline", "NEXT": r"Next Capital", "BMA": r"BMA Capital", "TAURUS": r"Taurus",
          "INSIGHT": r"Insight Sec", "KTRADE": r"K-?Trade", "DARSON": r"Darson", "SHERMAN": r"Sherman", "SCS": r"SCS Research|scstrade",
          "FOUNDATION": r"Foundation Sec", "IIS": r"Ismail Iqbal"}
PICK_DAYS = 10      # sessions a short-term pick gets to reach its target or stop
MIN_N = 20          # fewer scored calls than this: no verdict
N = r"\(?-?[\d,]+(?:\.\d+)?\)?"


# ---------------------------------------------------------------- reading
def clean(t: str) -> str:
    """Some PDFs come out as /uni004B codes and doubled spaces."""
    t = re.sub(r"/uni([0-9A-Fa-f]{4})", lambda m: chr(int(m.group(1), 16)), t or "")
    t = t.replace("’", "'").replace("‘", "'").replace("–", "-").replace("\u00a0", " ")
    t = re.sub(r"[ \t]+", " ", t)
    return re.sub(r"(\d) ?-(DMA)", r"\1-\2", re.sub(r" ?\n ?", "\n", t))


def pdf_text(data: bytes, pages: int = 130) -> str:
    import io

    from pypdf import PdfReader
    r = PdfReader(io.BytesIO(data))
    return clean("\n".join((p.extract_text() or "") for p in r.pages[:pages]))


def num(x) -> float | None:
    try:
        v = float(str(x).strip("()%").replace(",", ""))
        return v if v > 0 else None
    except ValueError:
        return None


def parse_js(t: str) -> list[dict]:
    """JS Global's technical outlook: the picks with targets and the strategy table."""
    out, table = [], {}
    for s, strat, nums in re.findall(rf"^([A-Z][A-Z0-9]{{1,8}}) (.+?) ((?:{N} ){{11}}{N})\s*$", t, re.M):
        v = [num(x) for x in nums.split()]
        if s.startswith("KSE"):
            continue
        # Close High Low S2 S1 PIVOT R1 R2 RSI 30-DMA 50-DMA 200-DMA; a stop or trigger level sits before the close
        close, dma = v[0], {"30": v[9], "50": v[10], "200": v[11]}
        lev = re.search(r"(stoploss|target|above|below) (?:(\d+)-DMA|([\d,]+\.\d+))", strat)
        level = (dma.get(lev.group(2)) if lev.group(2) else num(lev.group(3))) if lev else None
        low = strat.lower()
        call = "buy" if low.startswith(("buy on dips", "stay long", "stop buying")) else \
            "sell" if low.startswith(("sell on strength", "stop selling")) else ""
        table[s] = close
        if call:
            out.append({"s": s, "call": call, "kind": "view", "ref": close, "stop": level if "stoploss" in low else None})
    for s, strat, a, b, st in re.findall(
            rf"^([A-Z][A-Z0-9]{{1,8}}) ?: [^\n]*\nStrategy ?: ?'(Buy on dips|Sell on Strength)' ?- ?targeting Rs ?({N}) ?& ?Rs ?({N}) ?; ?stop-?loss at Rs ?({N}?)\.?\s*$",
            t, re.M):
        if s in table or not table:
            out.append({"s": s, "call": "buy" if strat.startswith("Buy") else "sell", "kind": "pick", "ref": table.get(s),
                        "t1": num(a), "t2": num(b), "stop": num(st)})
    return out


def parse_table(t: str) -> list[dict]:
    """Recommendation tables: AHL (code company price target return% stance) and IGI (code target price upside% rating)."""
    out = {}
    i = t.find("Recommendation Summary")
    body = t[i:] if i >= 0 else t
    # AHL: names can wrap onto a second line; a row without a target must not take the next row's numbers
    for m in re.finditer(rf"^([A-Z]{{2,8}}) ([A-Z][^\n\d]*?(?:\n(?![A-Z]{{2,8}} [A-Z])[^\n\d]{{1,40}}?)?) ({N}) ({N}) (-?[\d.]+) (Buy|Hold|Sell|Neutral)\b", body, re.M):
        s, _, px, tp, up, st = m.groups()
        px, tp = num(px), num(tp)
        if px and tp and abs((tp / px - 1) * 100 - float(up)) < 25:   # their return adds dividends to the upside
            out[s] = {"s": s, "call": st.lower().replace("neutral", "hold"), "kind": "target", "ref": px, "t1": tp}
    if not out:
        for s, tp, px, up, st in re.findall(rf"^([A-Z]{{2,8}}) ({N}) ({N}) (-?\d+)% (Buy|Hold|Sell|Neutral)\b", body, re.M):
            px, tp = num(px), num(tp)
            if px and tp and abs((tp / px - 1) * 100 - float(up)) < 3:
                out[s] = {"s": s, "call": st.lower().replace("neutral", "hold"), "kind": "target", "ref": px, "t1": tp}
    return list(out.values())


def parse_note(t: str, title: str, d: str, known: set[str]) -> list[dict]:
    """One company's note: 'maintain BUY ... Dec-2025 TP of Rs250' / 'Jun'26 target price of PKR 1,136/share'. Only when
    the title names one company and the text one rating; the price is taken from PSX on the report date."""
    syms = [s for s in dict.fromkeys(re.findall(r"\(([A-Z]{2,8})\)|(?:^|[- :])([A-Z]{2,8}):", title)) if s]
    syms = [a or b for a, b in syms]
    syms = [s for s in dict.fromkeys(syms) if s in known]
    if len(syms) != 1:
        return []
    m = re.search(rf"(?:(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* ?[-' ]* ?(?:20)?(2\d) )?(?:\n)?(?:DCF[- ]*based |reserves-based |revised )*"
                  rf"(?:target price|\(?TP\)?)(?: \(TP\))?(?: of {syms[0]})?(?: of| at) (?:Rs|PKR)\.? ?([\d,]+(?: ?\d{{3}})?(?:\.\d+)?)", t, re.I)
    rate = re.search(r"\b(?:maintain|reiterate|have)[^.\n]{0,30}\b(buy|hold|sell)\b|\b(buy|hold|sell)\b['\"]? (?:stance|call|rating|recommendation|reiterated|maintained)|; (buy|hold|sell)\b", t, re.I)
    tp = num(m.group(3).replace(" ", "")) if m else None
    if not tp or not rate:
        return []
    due = f"20{m.group(2)}-{datetime.strptime(m.group(1)[:3], '%b').month:02d}-28" if m.group(2) else \
        f"{date.fromisoformat(d) + timedelta(days=365)}"
    return [{"s": syms[0], "call": next(x for x in rate.groups() if x).lower(), "kind": "target", "t1": tp, "due": due}]


def parse_scs(notes: dict[str, list[dict]]) -> list[dict]:
    """SCS analysts' notes: 'accumulate within the PKR a - b range, upside targets PKR x, y, z, stop-loss PKR s'."""
    out = []
    for sym, rows in (notes or {}).items():
        if sym.startswith("KSE"):
            continue
        for x in rows:
            t = clean(x.get("text") or "").split("yesterday")[0]
            if not re.search(r"accumulat|buying opportunity", t, re.I) or not x.get("date"):
                continue
            tg = re.search(r"targets?[^.]*?(?:PKR|Rs\.?) ?([\d,]+(?:\.\d+)?)(?:,? (?:and )?(?:PKR |Rs\.? ?)?([\d,]+(?:\.\d+)?))?", t, re.I)
            rg = re.search(r"within the (?:PKR|Rs\.?) ?([\d.,]+) ?- ?([\d.,]+)", t)
            sl = re.search(r"stop-?loss[^.]*?(?:PKR|Rs\.?) ?([\d,]+(?:\.\d+)?)", t, re.I)
            if tg:
                out.append({"b": "SCS", "d": x["date"], "s": sym, "call": "buy", "kind": "pick",
                            "ref": num(rg.group(2)) if rg else None, "t1": num(tg.group(1)),
                            "t2": num(tg.group(2)) if tg.group(2) else None, "stop": num(sl.group(1)) if sl else None,
                            "src": "scstrade.com analyst opinions"})
    return out


def broker_of(t: str) -> str:
    """The broker a report belongs to: the name found most often (reports quote others now and then)."""
    n = {k: len(re.findall(p, t, re.I if k in ("AKD", "TOPLINE", "TAURUS") else 0)) for k, p in _WORDS.items()}
    k = max(n, key=n.get)
    return k if n[k] else ""


def date_of(t: str) -> str:
    for m in re.finditer(r"\b(\d{1,2})?(?:st|nd|rd|th)?[ -]?(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.? ?-?(\d{1,2})?(?:st|nd|rd|th)?,? ?-?(20\d\d)\b", t[:6000]):
        dd = m.group(3) or m.group(1)
        if dd:
            try:
                return f"{datetime.strptime(f'{dd} {m.group(2)} {m.group(4)}', '%d %b %Y'):%Y-%m-%d}"
            except ValueError:
                continue
    return ""


def due_of(t: str, d: str) -> str:
    """Target date of a year-end table ("TP Dec'26", "Target period as Dec 2026"); else the end of that year."""
    m = re.search(r"(?:TP|Target)[^\n]{0,60}\n?[^\n]{0,20}?(Jun|Dec)[a-z]*[ '-]*(?:20)?(2\d)\b", t)
    if m:
        return f"20{m.group(2)}-{'12-31' if m.group(1) == 'Dec' else '06-30'}"
    y = int(d[:4]) + (1 if d[5:7] in ("10", "11", "12") else 0)
    return f"{y}-12-31"


READ = """Read this Pakistani brokerage research text. List every call on a PSX-listed stock that the BROKER ITSELF makes
(a rating Buy / Hold / Sell, a target price, or a trading strategy with target and stop-loss). Ignore quotes of others,
index levels and past prices. Use only numbers printed in the text. JSON only:
{"calls":[{"symbol":"PSX ticker","call":"buy|hold|sell","price":number or null,"target":number or null,
"target2":number or null,"stop":number or null,"target_date":"YYYY-MM or empty","short_term":true or false}]}

TEXT:
"""


def read_any(t: str, cfg: dict, known: set[str]) -> list[dict]:
    """Calls in any broker report: the known layouts first, then Gemini with every number checked against the text."""
    got = parse_js(t) or parse_table(t)
    if got:
        return got
    from . import analysis
    hits = [m.start() for m in re.finditer(r"target price|\bTP\b|\bBUY\b|stop-?loss|Recommendation|\bBuy\b", t)]
    if not hits or not analysis.available(cfg):
        return []
    text = t if len(t) < 40000 else "\n...\n".join(t[max(0, h - 700):h + 700] for h in hits[::max(1, len(hits) // 25)])[:40000]
    j = analysis.call_parts(cfg, [{"text": READ + text}], timeout=90, research=True) or {}
    have = {num(x) for x in re.findall(N, t)}
    out = []
    for c in (j.get("calls") or [])[:60]:
        s = str(c.get("symbol") or "").upper().strip()
        call = str(c.get("call") or "").lower()
        v = {k: num(c.get(k)) if c.get(k) else None for k in ("price", "target", "target2", "stop")}
        if s not in known or call not in ("buy", "hold", "sell") or any(x and x not in have for x in v.values()):
            continue
        if not re.search(rf"\b{re.escape(s)}\b", t) or not (v["target"] or v["stop"]):
            continue
        td = str(c.get("target_date") or "")
        out.append({"s": s, "call": call, "kind": "pick" if c.get("short_term") and v["stop"] else "target", "ref": v["price"],
                    "t1": v["target"], "t2": v["target2"], "stop": v["stop"],
                    "due": f"{td[:7]}-28" if re.fullmatch(r"20\d\d-\d\d.*", td) else ""})
    return out


# ---------------------------------------------------------------- store
def known_symbols() -> set[str]:
    try:
        from . import prices
        return set(prices.load(prices.LIVE_PATH)["sym"].unique())
    except Exception:  # noqa: BLE001
        return set(load()["s"])


def load() -> pd.DataFrame:
    f = [pd.read_csv(p, dtype={"d": str, "due": str}) for p in (SEED, LIVE) if p.exists()]
    df = pd.concat(f, ignore_index=True) if f else pd.DataFrame(columns=COLS)
    return df.reindex(columns=COLS).drop_duplicates(["b", "d", "s", "kind"], keep="last").reset_index(drop=True)


def add(rows: list[dict]) -> int:
    """New calls into the live file; returns how many were not known before."""
    if not rows:
        return 0
    old = load()
    new = pd.DataFrame(rows).reindex(columns=COLS)
    key = set(map(tuple, old[["b", "d", "s", "kind"]].astype(str).values))
    new = new[[tuple(x) not in key for x in new[["b", "d", "s", "kind"]].astype(str).values]].drop_duplicates(["b", "d", "s", "kind"])
    if len(new):
        live = pd.concat([pd.read_csv(LIVE, dtype={"d": str, "due": str}), new]) if LIVE.exists() else new
        LIVE.parent.mkdir(parents=True, exist_ok=True)
        live.to_csv(LIVE, index=False)
    return len(new)


def collect(days: int = 5) -> int:
    """The last days' public notes: JS Global's technical outlook, any recommendation table, SCS analysts' notes."""
    from .common import http
    from .sources import khi, scs_deep
    done = set(load()["src"].dropna().astype(str))
    rows: list[dict] = []
    known = known_symbols()
    for r in khi.research_reports(days):
        b = broker_of(r["broker"] + " " + r["title"])
        if r["url"] in done or not b or r["kind"] not in ("technical", "company"):
            continue
        try:
            t = pdf_text(http().get(r["url"], timeout=40).content)
        except Exception as e:  # noqa: BLE001
            log.warning("broker note not read (%s): %s", b, type(e).__name__)
            continue
        d = str(r["date"])[:10]
        got = (parse_js(t) if r["kind"] == "technical" else []) or parse_table(t) or parse_note(t, r["title"], d, known)
        for c in got:
            rows.append({"b": b, "d": d, "src": r["url"], **({"due": due_of(t, d)} if c["kind"] == "target" else {}), **c})
    try:
        rows += parse_scs(scs_deep.opinions())
    except Exception as e:  # noqa: BLE001
        log.warning("SCS notes not read: %s", type(e).__name__)
    n = add(rows)
    log.info("broker calls: %d new", n)
    return n


# ---------------------------------------------------------------- scoring
def splits(px: pd.DataFrame) -> pd.Series:
    """Split / bonus factor of each session: PSX's reference price against the last close. Only cuts of 20%+ count:
    big cash dividends (NBP Rs 35, Mar 2026: 15%) lower the reference price too, and a price target is not reduced
    for a dividend. Small bonus issues (under 25%) are therefore missed: they leave a target slightly too high."""
    c0 = px["c"].shift()
    f = px["ref"] / c0
    hit = ((px["c"] - c0).abs() > (0.105 * c0).clip(lower=1.05)) & f.between(0.04, 0.805)
    return f.where(hit, 1.0).fillna(1.0)


def payouts(x: pd.DataFrame) -> pd.Series:
    """Factor of each session for splits, bonus issues AND cash dividends: PSX's reference price against the last close.
    A reference price is believed only when the close lies inside the price band around it."""
    f = x["ref"] / x["c"].shift()
    ok = f.between(0.04, 0.997) & ((x["c"] - x["ref"]).abs() <= (0.105 * x["ref"]).clip(lower=1.05))
    return f.where(ok, x["f"]).fillna(1.0)


def _frames(raw: pd.DataFrame, syms: set[str]) -> dict[str, pd.DataFrame]:
    out = {}
    d = raw[raw["sym"].isin(syms)].copy()
    d["date"] = pd.to_datetime(d["date"])
    for s, x in d.groupby("sym"):
        x = x[x["c"] > 0].sort_values("date").drop_duplicates("date", keep="last").set_index("date")
        x["o"] = x["o"].where(x["o"] > 0, x["c"])
        x["f"] = splits(x)
        x["cum"] = x["f"].cumprod()
        x["tot"] = payouts(x).cumprod()      # splits, bonus issues and cash dividends
        x["h"], x["l"] = x[["h", "o", "c"]].max(axis=1), x[["l", "o", "c"]].where(x[["l", "o", "c"]] > 0).min(axis=1)
        out[s] = x
    return out


def score(calls: pd.DataFrame, raw: pd.DataFrame, idx_c: pd.Series, idx_o: pd.Series) -> pd.DataFrame:
    """One row per scored call. idx_c / idx_o = KSE-100 closes and opens by date."""
    P = _frames(raw, set(calls["s"]))
    out = []
    first_view: dict = {}
    for r in calls.sort_values("d").itertuples():
        px, sgn = P.get(r.s), 1 if r.call == "buy" else -1
        if px is None:
            out.append({**r._asdict(), "state": "no price"})
            continue
        d = pd.Timestamp(r.d)
        if r.kind == "view":   # a view repeated every day is one call: only the day it starts (or changes)
            last = first_view.get((r.b, r.s))
            first_view[(r.b, r.s)] = (r.call, d)
            if last and last[0] == r.call and (d - last[1]).days <= 14:
                continue
        o = {**r._asdict(), "state": "open"}
        if r.kind == "target":
            k = px.index.searchsorted(d, side="right") - 1
            end = pd.Timestamp(r.due) if isinstance(r.due, str) and r.due else px.index[-1]
            w = px.iloc[k + 1:].loc[:end] if k >= 0 else px.iloc[:0]
            if k < 0 or not len(w) or not r.t1:
                o["state"] = "no price"
            else:
                adj = w["cum"] / px["cum"].iloc[k]      # targets move with splits after the call
                base = float(r.ref) if r.ref and r.ref == r.ref else float(px["c"].iloc[k])
                if abs(base / px["c"].iloc[k] - 1) > 0.15:   # the printed price is not this stock's price then: do not score
                    o["state"] = "price mismatch"
                else:
                    last = w.index[-1]
                    o.update(now=float(w["c"].iloc[-1]), tnow=float(r.t1 * adj.iloc[-1]), rnow=float(base * adj.iloc[-1]),
                             ret=float(w["c"].iloc[-1] / (base * w["tot"].iloc[-1] / px["tot"].iloc[k]) - 1), need=float(r.t1 / base - 1),
                             hit=bool(((w["h"] >= r.t1 * adj) if r.t1 >= base else (w["l"] <= r.t1 * adj)).any()),
                             bm=float(idx_c.asof(last) / idx_c.asof(d) - 1), end=last,
                             state="done" if px.index[-1] >= end else "running")
            out.append(o)
            continue
        k = px.index.searchsorted(d, side="left" if r.b == "JS" else "right")
        if k >= len(px):
            out.append(o)
            continue
        e = px.iloc[k]
        if (px.index[k] - d).days > 10:
            o["state"] = "no price"
            out.append(o)
            continue
        ent = float(e["o"])
        o.update(entry=ent, eday=px.index[k])
        w = px.iloc[k:k + 20]
        adj, tot = w["cum"] / w["cum"].iloc[0], w["tot"] / w["tot"].iloc[0]
        i0 = idx_o.get(px.index[k])
        i0 = i0 if i0 and i0 == i0 else idx_c.asof(px.index[k] - pd.Timedelta(days=1))
        for h in (5, 20):
            if len(w) >= h:
                o[f"r{h}"] = float(w["c"].iloc[h - 1] / (ent * tot.iloc[h - 1]) - 1)
                o[f"x{h}"] = o[f"r{h}"] - float(idx_c.asof(w.index[h - 1]) / i0 - 1)
        if r.kind == "view":
            o["state"] = "done" if "r20" in o else "open"
        elif r.t1 and r.t1 == r.t1:
            t1, st = float(r.t1), float(r.stop) if r.stop and r.stop == r.stop else None
            if (sgn * (t1 - ent) <= 0) or (st and sgn * (ent - st) <= 0):
                o["state"] = "void"      # opened beyond the target or the stop: nobody could take it
            else:
                for j in range(min(PICK_DAYS, len(w))):
                    hi, lo, a = w["h"].iloc[j], w["l"].iloc[j], adj.iloc[j]
                    ht = hi >= t1 * a if sgn > 0 else lo <= t1 * a
                    hs = bool(st) and (lo <= st * a if sgn > 0 else hi >= st * a)
                    if hs or ht:
                        o.update(state="stop" if hs else "target", both=bool(hs and ht), days=j + 1,
                                 trade=sgn * ((st if hs else t1) / ent - 1))
                        break
                else:
                    if len(w) >= PICK_DAYS:
                        o.update(state="neither", days=PICK_DAYS,
                                 trade=sgn * float(w["c"].iloc[PICK_DAYS - 1] / (ent * tot.iloc[PICK_DAYS - 1]) - 1))
        out.append(o)
    df = pd.DataFrame(out)
    for c in ("trade", "x5", "x20", "r5", "r20", "ret", "bm", "hit", "need", "now", "tnow", "rnow", "entry", "both", "days", "end", "eday"):
        if c not in df:
            df[c] = None
    return df


# ---------------------------------------------------------------- summary
# Year-end KSE-100 targets published by the brokers themselves or in the press: (broker, target, published, source)
INDEX_TARGETS = {"2026-12-31": [
    ("AKD Securities", 263800, "Jan 2026", "profit.pakistantoday.com.pk"), ("IGI Finex", 215000, "Dec 2025", "IGI strategy 2026"),
    ("Arif Habib (AHL)", 208000, "Dec 2025", "AHL strategy 2026"), ("Taurus", 206000, "Dec 2025", "inp.net.pk"),
    ("Topline", 203000, "Nov 2025", "propakistani.pk")]}


def name(b: str) -> str:
    return NAMES.get(b, b)


def short_stats(sc: pd.DataFrame, b: str) -> dict | None:
    """The short-term picks of one broker (buys and sells together)."""
    g = sc[(sc["b"] == b) & (sc["kind"] == "pick") & sc["trade"].notna()]
    if not len(g):
        return None
    x = pd.to_numeric(g["x20"]).dropna() * g.loc[pd.to_numeric(g["x20"]).dropna().index, "call"].map({"buy": 1, "sell": -1})
    # calls of one month share the same market: the t-statistic is on monthly averages
    m = x.groupby(pd.to_datetime(g.loc[x.index, "eday"]).dt.to_period("M")).mean()
    t = float(m.mean() / (m.std() / len(m) ** 0.5)) if len(m) >= 6 and m.std() else None
    return {"n": len(g), "target": float((g["state"] == "target").mean()), "stop": float((g["state"] == "stop").mean()),
            "avg": float(pd.to_numeric(g["trade"]).mean()), "n20": len(x), "x20": float(x.mean()) if len(x) else None,
            "beat": float((x > 0).mean()) if len(x) else None, "t": t, "since": str(g["d"].min()),
            "up": float((g["t1"] / g["entry"] - 1).abs().mean()), "dn": float((1 - g["stop"] / g["entry"]).abs().mean())}


def target_lists(sc: pd.DataFrame, b: str | None = None) -> list[dict]:
    """Year-end Buy calls grouped by report (at least 10 stocks), newest first."""
    g = sc[(sc["kind"] == "target") & (sc["call"] == "buy") & sc["ret"].notna()]
    out = []
    for (br, d), x in g.groupby(["b", "d"]):
        if (b and br != b) or len(x) < 10:
            continue
        r, bm = pd.to_numeric(x["ret"]), pd.to_numeric(x["bm"])
        out.append({"b": br, "d": d, "n": len(x), "need": float(pd.to_numeric(x["need"]).mean()), "got": float(r.mean()),
                    "kse": float(bm.mean()), "hit": int(x["hit"].astype(bool).sum()), "beat": float((r > bm).mean()),
                    "due": str(x["due"].iloc[0]), "end": max(x["end"]), "done": bool((x["state"] == "done").all())})
    return sorted(out, key=lambda r: r["d"], reverse=True)


def verdict(s: dict | None) -> str:
    """A plain sentence on the short-term picks; never stronger than the numbers allow."""
    if not s or s["n"] < MIN_N:
        return "Too few scored picks for a verdict yet."
    t = s.get("t")
    if t is not None and t <= -2:
        return "Following these picks lost against the KSE-100, and by more than chance explains."
    if t is not None and t >= 2 and s["avg"] > 0.005:
        return "These picks beat the KSE-100 by more than chance explains."
    return "No proven edge: about a coin flip, before trading costs of roughly 0.5%."


# ---------------------------------------------------------------- cards
def _p(x, d=0) -> str:
    if x is None or x != x:
        return "-"
    v = round(x * 100, d)
    return f"{v:+.{d}f}%" if v else f"{0:.{d}f}%"


def _day(d, y=False) -> str:
    t = pd.Timestamp(d)
    return f"{t.day} {t:%b %Y}" if y else f"{t.day} {t:%b}"


def _card(cfg: dict, kicker: str, title: list[str], tiles: list[tuple], blocks: list[dict], notes: list[str], src: str) -> bytes:
    """Kicker, title lines, up to 4 number tiles, tables ({head, cols[(label, x, align)], rows[[(text, colour, bold)]]}),
    plain sentences, source line. Large type: these are read on a phone."""
    import textwrap

    from .cards import CREAM, GOLD, Card
    c = Card(cfg, "economy", 3200)
    t, L = c.t, c.L
    y = 150
    c.text(L, y + 10, kicker.upper(), 17, GOLD, bold=True)
    for i, ln in enumerate(title):
        c.text(L, y + 68 + 60 * i, ln, min(48, 1000 / max(1, len(ln)) / 0.78), CREAM, serif=True)
    y += 68 + 60 * len(title)
    if tiles:
        w = (1000 - 20 * (len(tiles) - 1)) / len(tiles)
        for i, (lab, val, col) in enumerate(tiles):
            x = L + i * (w + 20)
            c.rect(x, y, w, 140, t["panel"], radius=18, edge=t["edge"])
            c.text(x + 20, y + 38, lab, min(16, (w - 34) / max(1, len(lab)) / 0.80), t["muted"], bold=True)
            c.text(x + 20, y + 95, val, 33, col or CREAM, bold=True)
        y += 170
    for b in blocks:
        rh, n = b.get("rh", 62), len(b["rows"])
        h = 118 + rh * n
        c.rect(L, y, 1000, h, t["panel"], radius=20, edge=t["edge"])
        c.text(L + 26, y + 36, b["head"], 20, t["accent"], bold=True)
        for lab, x, al in b["cols"]:
            c.text(L + x, y + 82, lab, 13.5, t["muted"], bold=True, ha=al)
        c.line(L + 26, y + 106, L + 974, y + 106, color=t["edge"], lw=1.4)
        for i, row in enumerate(b["rows"]):
            yy = y + 106 + rh * i + rh / 2
            if i:
                c.line(L + 26, yy - rh / 2, L + 974, yy - rh / 2, color=t["edge"], lw=0.7)
            for (_, x, al), (s, col, bold) in zip(b["cols"], row):
                c.text(L + x, yy, s, b.get("size", 19), col or CREAM, bold=bold, ha=al)
        y += h + 26
    for s in notes:
        for ln in textwrap.wrap(s, 72):
            c.text(L, y + 12, ln, 19, CREAM)
            y += 33
        y += 12
    for ln in textwrap.wrap(src, 100):
        c.text(L, y + 10, ln, 13.5, t["muted"])
        y += 24
    c.footer()
    return c.png()


OUT = {"target": "target hit", "stop": "stop hit", "neither": "neither", "open": "still open", "void": "not fillable"}


def _pick_rows(g: pd.DataFrame, with_broker: bool = False) -> list[list[tuple]]:
    from .cards import DOWN, UP
    rows = []
    for r in g.itertuples():
        col = UP if r.state == "target" else DOWN if r.state == "stop" else None
        res = OUT.get(r.state, r.state) + (f" ({_p(r.trade, 1)})" if r.trade == r.trade and r.trade is not None else "")
        ent = r.entry if r.entry and r.entry == r.entry else r.ref
        rows.append([(_day(r.d), None, False), ((f"{name(r.b)[:12]} " if with_broker else "") + r.s, None, True), (r.call.upper(), None, False),
                     (f"{ent:,.2f}" if ent and ent == ent else "-", None, False), (f"{r.t1:,.2f}", None, False),
                     (f"{r.stop:,.2f}" if r.stop == r.stop else "-", None, False), (res, col, True)])
    return rows


PICK_COLS = [("NOTE", 26, "left"), ("STOCK", 130, "left"), ("CALL", 262, "left"), ("BOUGHT AT", 462, "right"),
             ("TARGET", 590, "right"), ("STOP", 712, "right"), ("WHAT HAPPENED", 974, "right")]
TGT_COLS = [("STOCK", 26, "left"), ("CALLED AT", 250, "right"), ("TARGET", 400, "right"), ("PROMISED", 545, "right"),
            ("END / NOW", 705, "right"), ("DELIVERED", 860, "right"), ("REACHED?", 974, "right")]


def _tgt_rows(g: pd.DataFrame) -> list[list[tuple]]:
    from .cards import DOWN, UP
    return [[(r.s, None, True), (f"{r.rnow:,.1f}", None, False), (f"{r.tnow:,.1f}", None, False), (_p(r.need), None, False),
             (f"{r.now:,.1f}", None, False), (_p(r.ret), UP if r.ret > 0 else DOWN, True),
             ("yes" if r.hit else "no", UP if r.hit else DOWN, False)] for r in g.itertuples()]


def league_card(cfg: dict, sc: pd.DataFrame, idx_c: pd.Series) -> tuple[bytes, str]:
    """All brokers on one image: the index targets for this year end, the Buy lists, the short-term picks."""
    from .cards import DOWN, UP
    today, now = idx_c.index[-1], float(idx_c.iloc[-1])
    due = next((k for k in sorted(INDEX_TARGETS) if k >= f"{today:%Y-%m-%d}"), max(INDEX_TARGETS))
    if f"{today:%Y-%m-%d}" > due:
        now = float(idx_c.asof(pd.Timestamp(due)))
    it = INDEX_TARGETS[due]
    lists = target_lists(sc)
    shorts = [(b, short_stats(sc, b)) for b in sorted(sc["b"].unique())]
    shorts = [(b, s) for b, s in shorts if s and s["n"] >= 5]
    cur = [x for x in lists if x["due"][:7] == due[:7]]
    first = {x["b"]: x for x in reversed(sorted(cur, key=lambda r: r["d"]))}   # each broker's first list for this year end
    pro = sum(x["need"] * x["n"] for x in first.values()) / max(1, sum(x["n"] for x in first.values()))
    got = sum(x["got"] * x["n"] for x in first.values()) / max(1, sum(x["n"] for x in first.values()))
    kse = max(first.values(), key=lambda x: x["n"])["kse"] if first else None
    avg = sum(x[1] for x in it) / len(it)
    blocks = [{"head": f"KSE-100 targets for {_day(due, True)}", "cols": [("BROKER", 26, "left"), ("SAID IN", 420, "left"), ("TARGET", 700, "right"),
               ("INDEX NOW IS", 974, "right")],
               "rows": [[(b, None, True), (w, None, False), (f"{x:,}", None, False),
                         (f"{abs(now / x - 1) * 100:.0f}% {'below' if now < x else 'above'}", DOWN if now < x else UP, True)] for b, x, w, _ in it]}]
    blocks.append({"head": "Their Buy lists with year-end targets", "cols": [("BROKER, DATE", 26, "left"), ("BUYS", 440, "right"), ("PROMISED", 580, "right"),
                   ("DELIVERED", 725, "right"), ("KSE-100", 850, "right"), ("REACHED", 974, "right")],
                   "rows": [[(f"{x['b']}  {_day(x['d'], True)}", None, True), (str(x["n"]), None, False), (_p(x["need"]), None, False),
                             (_p(x["got"]), UP if x["got"] > 0 else DOWN, True), (_p(x["kse"]), None, False),
                             (f"{x['hit']} of {x['n']}", None, False)] for x in lists[:6]]})
    if shorts:
        blocks.append({"head": "Their short-term picks (first target or stop, 10 sessions)",
                       "cols": [("BROKER", 26, "left"), ("PICKS", 440, "right"), ("TARGET FIRST", 610, "right"), ("STOP FIRST", 760, "right"), ("AVG TRADE", 974, "right")],
                       "rows": [[(name(b), None, True), (str(s["n"]), None, False), (f"{s['target'] * 100:.0f}%", None, False),
                                 (f"{s['stop'] * 100:.0f}%", None, False), (_p(s["avg"], 1), UP if s["avg"] > 0 else DOWN, True)] for b, s in shorts]})
    notes = ["Promised = the target against the price on the day of the report. Delivered = what the price did until the target date, or until now. "
             "Reached = the target was touched at any time in between.",
             ("In the boom year 2025 almost every target was reached; in 2026 the same method missed most of them. " if due[:4] == "2026" else "")
             + "Use a broker's list for ideas, never its target as your selling price."]
    png = _card(cfg, f"Broker track record  |  {_day(today, True)}", ["What the brokers said,", "and what happened"],
                [("Buys promised", _p(pro), None), ("Buys delivered", _p(got), UP if got > 0 else DOWN), ("KSE-100 same days", _p(kse), None),
                 ("Avg index target", f"{avg / 1000:.0f}K", None)], blocks, notes,
                "Sources: the brokers' own published reports (AHL, IGI, JS Global via Karachi Stocks), SCS notes, press for index targets; prices PSX. "
                "Dividends counted for the stocks and the KSE-100; targets adjusted for splits.")
    cap = [f"<b>Broker track record, {_day(today, True)}</b>",
           f"KSE-100 now {now:,.0f}. Brokers' targets for {_day(due, True)}: {min(x[1] for x in it):,} to {max(x[1] for x in it):,}. "
           + ("None was reached." if float(idx_c.loc["2025-11-01":].max()) < min(x[1] for x in it) else ""),
           f"Their Buy lists for this year promised {_p(pro)} on average and delivered {_p(got)}; the KSE-100 did {_p(kse)}."]
    cap += [f"{name(b)} short-term picks: target first {s['target'] * 100:.0f}%, stop first {s['stop'] * 100:.0f}% of {s['n']}. {verdict(s)}"
            for b, s in shorts if s["n"] >= MIN_N]
    cap.append("Send /broker JS, /broker AHL or /broker FFC for one broker or one stock.")
    return png, "\n".join(cap)


def broker_card(cfg: dict, sc: pd.DataFrame, b: str) -> tuple[bytes, str] | None:
    """One broker: its numbers and its latest calls with what happened to each."""
    from .cards import DOWN, UP
    g = sc[sc["b"] == b]
    if not len(g):
        return None
    s, lists = short_stats(sc, b), target_lists(sc, b)
    picks = g[(g["kind"] == "pick") & ~g["state"].isin(["no price", "void"])].sort_values(["d", "s"], ascending=[False, True]).head(14)
    tg = g[(g["kind"] == "target") & g["ret"].notna()]
    blocks, tiles, notes = [], [], []
    if s:
        tiles = [("Picks scored", str(s["n"]), None), ("Target first", f"{s['target'] * 100:.0f}%", None), ("Stop first", f"{s['stop'] * 100:.0f}%", None),
                 ("Average trade", _p(s["avg"], 1), UP if s["avg"] > 0 else DOWN)]
        blocks.append({"head": "Latest picks and what happened", "cols": PICK_COLS, "rows": _pick_rows(picks), "size": 17.5, "rh": 56})
        notes.append(verdict(s) + (f" After 20 sessions the picks were {_p(s['x20'], 1)} against the KSE-100 on average, and {s['beat'] * 100:.0f}% beat it."
                                   if s["n20"] >= MIN_N else ""))
    if len(tg):
        x = lists[-1] if lists and lists[-1]["done"] else None
        cur = next((r for r in reversed(lists) if not r["done"]), lists[0] if lists else None)   # the first list for the running year
        if cur:
            if not tiles:
                tiles = [("Buy calls", str(cur["n"]), None), ("Promised", _p(cur["need"]), None), ("Delivered", _p(cur["got"]), UP if cur["got"] > 0 else DOWN),
                         ("KSE-100", _p(cur["kse"]), None)]
            w = tg[(tg["d"] == cur["d"]) & (tg["call"] == "buy")].copy()
            w["gap"] = pd.to_numeric(w["ret"]) - pd.to_numeric(w["need"])
            w = w.sort_values("ret", key=pd.to_numeric)
            if len(w) > 16:
                w = pd.concat([w.head(8), w.tail(8)])
                h = f"Buy list of {_day(cur['d'], True)}: 8 worst and 8 best of {cur['n']}"
            else:
                h = f"Buy list of {_day(cur['d'], True)}"
            blocks.append({"head": h, "cols": TGT_COLS, "rows": _tgt_rows(w), "size": 17.5, "rh": 52})
            notes.append(f"This list promised {_p(cur['need'])} on average by {_day(cur['due'], True)}; so far it delivered {_p(cur['got'])}, the KSE-100 "
                         f"{_p(cur['kse'])}. {cur['hit']} of {cur['n']} targets were touched and {cur['beat'] * 100:.0f}% of the stocks beat the index.")
        else:
            blocks.append({"head": "Company calls with a target price", "cols": TGT_COLS, "rows": _tgt_rows(tg.sort_values("d", ascending=False).head(14)), "size": 17.5, "rh": 52})
        if x:
            notes.append(f"To be fair: the list of {_day(x['d'], True)} promised {_p(x['need'])} and delivered {_p(x['got'])} by {_day(x['due'], True)} "
                         f"(KSE-100 {_p(x['kse'])}), {x['hit']} of {x['n']} targets touched.")
    if not notes:
        notes.append("Only single company calls so far: too few for a verdict.")
    if not blocks:
        op = g.sort_values("d", ascending=False).head(14)
        blocks = [{"head": "Calls saved, not scored yet", "cols": PICK_COLS[:6], "rows": [r[:6] for r in _pick_rows(op.assign(t1=op["t1"].fillna(0)))], "size": 17.5, "rh": 56}]
        notes = ["No finished calls yet: the result is added here as prices come in."]
    since = pd.Timestamp(g["d"].min())
    png = _card(cfg, f"Broker track record  |  calls since {since:%b %Y}", [f"{name(b)}:", "what they called before"], tiles, blocks, notes,
                "Bought at the next open after the note (JS notes: that morning's open). A day that touched both target and stop counts as the stop. "
                "Before trading costs, dividends counted, targets adjusted for splits. Source: the broker's own notes; prices PSX.")
    return png, "\n".join([f"<b>{name(b)}: track record</b>"] + notes)


def stock_card(cfg: dict, sc: pd.DataFrame, sym: str) -> tuple[bytes, str] | None:
    """One stock: every broker's target on it, and the latest short-term picks."""
    g = sc[sc["s"] == sym]
    tg = g[(g["kind"] == "target") & g["ret"].notna()].sort_values("d", ascending=False).head(10)
    pk = g[(g["kind"] == "pick") & ~g["state"].isin(["no price", "void"])].sort_values("d", ascending=False)
    if not len(tg) and not len(pk):
        return None
    from .cards import DOWN, UP
    blocks, notes = [], []
    if len(tg):
        rows = [[(f"{r.b}  {_day(r.d, True)}", None, True), (r.call.upper(), None, False), (f"{r.rnow:,.1f}", None, False), (f"{r.tnow:,.1f}", None, False),
                 (f"{r.now:,.1f}", None, False), (_p(r.ret), UP if r.ret > 0 else DOWN, True), ("yes" if r.hit else "no", UP if r.hit else DOWN, False)]
                for r in tg.itertuples()]
        blocks.append({"head": f"Target prices on {sym}", "cols": [("BROKER, DATE", 26, "left"), ("CALL", 335, "left"), ("PRICE THEN", 540, "right"), ("TARGET", 660, "right"),
                       ("END / NOW", 775, "right"), ("CHANGE", 880, "right"), ("REACHED", 974, "right")], "rows": rows, "size": 17.5, "rh": 56})
    done = pk[pk["trade"].notna()]
    if len(pk):
        blocks.append({"head": "Latest short-term picks", "cols": PICK_COLS, "rows": _pick_rows(pk.head(10)), "size": 17.5, "rh": 56})
    if len(done) >= 5:
        notes.append(f"{len(done)} short-term picks on {sym} scored: target first {(done['state'] == 'target').mean() * 100:.0f}%, stop first "
                     f"{(done['state'] == 'stop').mean() * 100:.0f}%, average trade {_p(pd.to_numeric(done['trade']).mean(), 1)} before costs.")
    notes.append("A broker's target is an opinion about the year end, not a level where the price stops. Prices and targets are adjusted for splits.")
    png = _card(cfg, "Broker track record", [f"{sym}: what the brokers", "called before"], [], blocks, notes,
                "Source: the brokers' own published notes; prices PSX, dividends counted.")
    return png, "\n".join([f"<b>{sym}: brokers' earlier calls</b>"] + notes)


# ---------------------------------------------------------------- running it
def _market() -> tuple[pd.DataFrame, pd.Series, pd.Series]:
    """Prices (the live file, and the long history where the job has it), KSE-100 closes and opens."""
    from . import prices
    from .common import date_from_ms
    from .sources import scs
    raw = prices.load(prices.LIVE_PATH)
    raw["date"] = pd.to_datetime(raw["date"])
    for p in (prices.HIST_PATH, ROOT / "data" / "history_2010.csv.gz"):
        if p.exists() and len(raw):
            h = pd.read_csv(p, usecols=["date", "sym", "o", "h", "l", "c", "v", "ref"])
            h["date"] = pd.to_datetime(h["date"])
            raw = pd.concat([h[(h["date"] < raw["date"].min()) & (h["date"] >= "2022-06-01")], raw], ignore_index=True)
            break
    rows = scs._post("MarketStatistics/MS_HistoricalIndices.aspx/chart",
                     {"par": "KSE 100", "rows": 5000, "date1": "06/01/2022", "date2": datetime.now().strftime("%m/%d/%Y")})
    c, o = {}, {}
    for r in rows:
        d = pd.Timestamp(date_from_ms(r["kse_index_date"]).strftime("%Y-%m-%d"))
        c[d], o[d] = float(r["kse_index_close"] or 0), float(r.get("kse_index_open") or 0)
    c, o = pd.Series(c).sort_index(), pd.Series(o).sort_index()
    return raw, c[c > 0], o[o > 0]


def scored() -> tuple[pd.DataFrame, pd.Series]:
    raw, c, o = _market()
    return score(load(), raw, c, o), c


def read_pdf(cfg: dict, items: list[dict]) -> tuple[list[str], set[str]]:
    """PDFs the owner forwarded (Telegram file ids): calls read, saved and scored from now on. Returns (lines, brokers)."""
    import os

    from .commands import _api
    from .common import http
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    known, seen = known_symbols(), set(load()["src"].astype(str))
    lines, brokers = [], set()
    for it in items[:10]:
        src = f"pdf:{it.get('u') or it['id'][-16:]}"
        nm = str(it.get("n") or "report")[:60]
        if src in seen:
            continue
        try:
            f = _api("getFile", file_id=it["id"])
            data = http().get(f"https://api.telegram.org/file/bot{token}/{f['file_path']}", timeout=60).content
            t = pdf_text(data)
        except Exception as e:  # noqa: BLE001  (never log the address: it contains the token)
            log.warning("forwarded report not read: %s", type(e).__name__)
            lines.append(f"{nm}: could not be opened (Telegram gives bots files up to 20 MB).")
            continue
        b = broker_of(t + " " + nm)
        d = date_of(t) or f"{date.today()}"
        if len(t) < 300:
            lines.append(f"{nm}: the pages are images, no text to read.")
            continue
        got = read_any(t, cfg, known)
        if b:
            brokers.add(b)
        for c in got:
            c.update(b=b or "OTHER", d=d, src=src)
            if c["kind"] == "target" and not c.get("due"):
                c["due"] = due_of(t, d)
        n = add(got)
        log.info("forwarded broker report: %d calls read, %d new", len(got), n)
        who = name(b) if b else "Broker not recognised"
        lines.append(f"{who}, {_day(d, True)}: " + (f"{len(got)} calls read ({', '.join(c['s'] for c in got[:12])}{'...' if len(got) > 12 else ''}), {n} new. "
                                                    "They are scored from now on." if got else "no stock call with a target or stop found."))
    return lines, brokers


def run(cfg: dict, dry: bool = False, what: str = "", pdfs: list[dict] | None = None, refresh: bool = True) -> None:
    """`what`: '' = the league card, a broker code (JS, AHL, IGI, SCS...) or a stock symbol."""
    from . import analysis
    from .state import State
    from .telegram import Sender
    s = Sender(dry)
    lines, brokers = [], set()
    if pdfs:
        analysis.init(State(), cfg)
        lines, brokers = read_pdf(cfg, pdfs)
    elif refresh:
        try:
            collect()
        except Exception:  # noqa: BLE001
            log.exception("broker notes: collecting failed")
    sc, idx = scored()
    out: list[tuple[bytes, str] | None] = []
    for w in [x.strip().upper() for x in what.split(",") if x.strip()] or ([""] if not pdfs else sorted(brokers)):
        out.append(league_card(cfg, sc, idx) if not w else broker_card(cfg, sc, w) if w in NAMES else stock_card(cfg, sc, w))
        if out[-1] is None:
            lines.append(f"{name(w)}: no earlier calls saved yet. Known brokers: {', '.join(b for b in NAMES if len(sc[sc['b'] == b]))}. "
                         "Forward a broker's PDF to this chat to add it.")
    if lines:
        s.send_admin("<b>Broker reports</b>\n" + "\n".join(lines))
    for i, x in enumerate(x for x in out if x):
        png, cap = x
        if dry:
            (ROOT / "out").mkdir(exist_ok=True)
            (ROOT / "out" / f"broker_{i}.png").write_bytes(png)
            print(cap)
        else:
            s.send_admin_photo(png, cap[:1000], name="broker")


def daily(cfg: dict, s, session: str, st: dict) -> None:
    """After the Lab's daily run: read the new notes; on Fridays the broker card (once a week)."""
    if not (cfg.get("brokers") or {}).get("enabled", True):
        return
    collect()
    if pd.Timestamp(session).weekday() != 4 or st.get("brokers_sent") == session:
        return
    sc, idx = scored()
    png, cap = league_card(cfg, sc, idx)
    if not s.dry:
        s.send_admin_photo(png, cap[:1000], name="brokers")
    st["brokers_sent"] = session
