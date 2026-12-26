"""Pakistan prices: a daily album (gold, silver, fuel, rupee, wholesale food, cotton, global commodities)
and a weekly album with the whole PBS inflation basket (51 SPI items + wheat, urea, DAP, cement, CNG).

Daily (weekdays, from `pk_prices.daily_after`, once the Karachi Stocks tables show a new market day):
  - Karachi Stocks (Business Recorder) `commodity` table: gold Rs per tola and per 10 g, gold / silver /
    platinum $ per ounce, crude, gas, metals, ICE cotton, CBOT wheat / corn / soybean, PMEX rice and maize.
  - `grainmarketall`: Lahore Akbari Mandi wholesale prices, quoted per 100 kg (ghee per 16 kg tin, tea per kg);
    shown per kg. Items whose unit we cannot confirm (almonds, dry dates, sogi, cinnamon) are left out.
  - `cotton_spot_rates`: Karachi Cotton Association spot rate, Rs per maund (first row; the second is per 40 kg).
  - PSO fuel list (state official.fuel), SBP interbank rupee (snap sbp + hist usdpkr), forex.pk open market.
  Change % = against the previous market day in the same table (fuel: since the previous PSO list).
Weekly (after PBS posts the SPI, normally Friday): the SPI report workbook's item table (national average price
this week, last week and a year ago, % changes) + Appendix B of the annex (wheat, flour, fertilizer, cement, CNG
city prices, averaged across the cities that report them).
Every number comes from the source table as published; nothing is estimated. A table that fails its checks
(too few items, a price moving more than 40% in a day) is not posted; the owner gets one note instead.
"""
from __future__ import annotations

import io
import re
from datetime import datetime, timedelta

from .common import esc, http, log

# --------------------------------------------------------------------- daily: Karachi Stocks tables
GLOBAL = [  # (name in the table, unit in the table, label, unit shown, group)
    ("Brent Crude Oil", None, "Brent crude", "$ per barrel", "Energy"),
    ("Wti Crude Oil", None, "WTI crude", "$ per barrel", "Energy"),
    ("Natural Gas", None, "Natural gas", "$ per mmBtu", "Energy"),
    ("Gold", "$ Per Ounce", "Gold", "$ per ounce", "Metals"),
    ("Silver", None, "Silver", "$ per ounce", "Metals"),
    ("Platinum", None, "Platinum", "$ per ounce", "Metals"),
    ("Palladium", None, "Palladium", "$ per ounce", "Metals"),
    ("Copper", None, "Copper", "$ per pound", "Metals"),
    ("Aluminum", None, "Aluminium", "$ per tonne", "Metals"),
    ("Icotton", None, "Cotton (New York)", "cents per pound", "Crops"),
    ("Iwheat", None, "Wheat (Chicago)", "cents per bushel", "Crops"),
    ("Icorn", None, "Corn (Chicago)", "cents per bushel", "Crops"),
    ("Isoybean", None, "Soybean (Chicago)", "cents per bushel", "Crops"),
]
LOCAL = [  # Pakistani prices in the same table
    ("Tolagold", "Rs Per Tola", "Gold, 24 carat", "Rs per tola"),
    ("Gold", "Rs Per 10 gms", "Gold, 24 carat", "Rs per 10 grams"),
    ("Lgmrrice", None, "Rice (PMEX)", "Rs per 100 kg"),
    ("Maizeld", None, "Maize (PMEX)", "Rs per 40 kg"),
]
# Lahore Akbari Mandi: name -> (label, divisor to get the shown unit, shown unit). Per 100 kg unless noted.
MANDI = {
    "Sugar": ("Sugar", 100, "kg"), "Gur": ("Gur", 100, "kg"), "Shakar": ("Shakar", 100, "kg"),
    "Ghee (16 kg)": ("Ghee, 16 kg tin", 1, "tin"), "Tea (Black)": ("Tea, black", 1, "kg"),
    "Tea (Green)": ("Tea, green", 1, "kg"),
    "Basmati Super (Old)": ("Rice, Basmati Super (old)", 100, "kg"),
    "Basmati Super (new)": ("Rice, Basmati Super (new)", 100, "kg"),
    "Kainat 1121": ("Rice, Kainat 1121", 100, "kg"), "Rice Basmati (386)": ("Rice, Basmati 386", 100, "kg"),
    "Basmati broken": ("Rice, Basmati broken", 100, "kg"),
    "Dal Masoor (Local)": ("Dal masoor (local)", 100, "kg"), "Dal Masoor (import)": ("Dal masoor (imported)", 100, "kg"),
    "Dal Mong (Washed)": ("Dal moong (washed)", 100, "kg"), "Dal Mong (Chilka)": ("Dal moong (chilka)", 100, "kg"),
    "Dal Mash (Washed)": ("Dal mash (washed)", 100, "kg"), "Dal Mash (Chilka)": ("Dal mash (chilka)", 100, "kg"),
    "Dal Chana (Thin)": ("Dal chana (thin)", 100, "kg"), "Dal Chana (Thick)": ("Dal chana (thick)", 100, "kg"),
    "Gram White": ("Chana, white", 100, "kg"), "Gram Black": ("Chana, black", 100, "kg"),
    "White Kidney Beans (Lobia)": ("Lobia, white", 100, "kg"), "Red Kidney Beans (Lobia)": ("Lobia, red", 100, "kg"),
    "Chilli (Sabat)": ("Red chilli, whole", 100, "kg"), "Chilli (Pissi)": ("Red chilli, ground", 100, "kg"),
    "Turmeric": ("Turmeric", 100, "kg"),
}
MAX_DAY_MOVE = 40.0  # % in one day: a table error, not a price


def _pct(new, old):
    return (new / old - 1) * 100 if new and old else None


def _fmt(v: float) -> str:
    return f"{v:,.0f}" if abs(v) >= 1000 else (f"{v:,.1f}" if abs(v) >= 100 else f"{v:,.2f}")


def _two_days(rows: list[dict], key) -> tuple[str | None, str | None, dict, dict]:
    """latest date, previous date, {key: row} for each."""
    days = sorted({r["date"] for r in rows if r.get("date")})
    if not days:
        return None, None, {}, {}
    last, prev = days[-1], (days[-2] if len(days) > 1 else None)
    a = {key(r): r for r in rows if r["date"] == last}
    b = {key(r): r for r in rows if r["date"] == prev} if prev else {}
    return last, prev, a, b


def daily_data(now: datetime, state) -> dict | None:
    from .sources import forex, khi
    frm, to = f"{now - timedelta(days=12):%Y-%m-%d}", f"{now:%Y-%m-%d}"
    com, gra = khi.commodities(frm, to), khi.grain(frm, to)
    if not com or not gra:
        return None
    d = {"problems": []}
    ck = lambda r: (r["name"], r["unit"])  # noqa: E731
    d["com_day"], d["com_prev"], ca, cb = _two_days(com, ck)

    def find(tab, name, unit):
        for (n, u), r in tab.items():
            if n == name and (unit is None or u == unit):
                return r
        return None

    def row(name, unit, label, shown):
        r, p = find(ca, name, unit), find(cb, name, unit)
        if not r:
            return None
        ch = _pct(r["close"], p["close"]) if p else None
        if ch is not None and abs(ch) > MAX_DAY_MOVE:
            d["problems"].append(f"{label} {ch:+.0f}% in a day")
            return None
        return {"label": label, "unit": shown, "price": r["close"], "chg": ch}

    d["global"] = [dict(x, group=g) for n, u, lab, sh, g in GLOBAL if (x := row(n, u, lab, sh))]
    d["local"] = [x for n, u, lab, sh in LOCAL if (x := row(n, u, lab, sh))]
    d["gold_tola"] = next((x for x in d["local"] if x["unit"] == "Rs per tola"), None)

    # wholesale prices change only now and then: compare with a week and a month earlier; an item not changed
    # in the whole 60+ day window is treated as not maintained and left out (named in the card note)
    gra_long = khi.grain(f"{now - timedelta(days=75):%Y-%m-%d}", to) or gra
    series: dict[str, dict] = {}
    for r in gra_long:
        if r.get("high") and r.get("date"):
            series.setdefault(r["name"], {})[r["date"]] = ((r.get("low") or r["high"]) + r["high"]) / 2
    days = sorted({r["date"] for r in gra if r.get("date")})
    d["mandi_day"] = days[-1] if days else None
    d["mandi"], d["mandi_stale"] = [], []
    last_day = datetime.strptime(d["mandi_day"], "%Y-%m-%d") if d["mandi_day"] else None

    def back(sr: dict, n: int):
        cut = f"{last_day - timedelta(days=n):%Y-%m-%d}"
        old = [v for k, v in sorted(sr.items()) if k <= cut]
        return old[-1] if old else None

    for name, (label, div, unit) in MANDI.items():
        r = next((x for x in gra if x["name"] == name and x["date"] == d["mandi_day"]), None)
        sr = series.get(name) or {}
        if not r or not r.get("high"):
            continue
        span = (last_day - datetime.strptime(min(sr), "%Y-%m-%d")).days if sr else 0
        if span >= 60 and len(set(sr.values())) == 1:
            d["mandi_stale"].append(label)
            continue
        mid = ((r.get("low") or r["high"]) + r["high"]) / 2
        wk, mo = _pct(mid, back(sr, 7)), _pct(mid, back(sr, 30))
        if wk is not None and abs(wk) > MAX_DAY_MOVE:
            d["problems"].append(f"{label} {wk:+.0f}% in a week")
            continue
        d["mandi"].append({"label": label, "unit": f"Rs per {unit}", "lo": (r.get("low") or r["high"]) / div,
                           "hi": r["high"] / div, "chg": wk, "month": mo})

    try:
        cot = khi.cotton(frm, to)
    except Exception:  # noqa: BLE001
        cot = []
    days = sorted({r["date"] for r in cot if r.get("date") and r.get("spot_rate")})
    if days:
        first = lambda day: next(r for r in cot if r["date"] == day and r.get("spot_rate"))  # noqa: E731
        a = first(days[-1])
        b = first(days[-2]) if len(days) > 1 else None
        d["cotton"] = {"price": a["spot_rate"], "day": days[-1], "chg": _pct(a["spot_rate"], b["spot_rate"]) if b else None}

    fuel = ((state.data.get("official") or {}).get("fuel") or {})
    if fuel.get("data"):
        pr, chg = fuel["data"]["prices"], fuel.get("chg") or {}
        d["fuel"] = {"effective": fuel["data"]["effective"],
                     **{k: {"price": pr[k], "rs": chg.get(k, 0.0),
                            "chg": _pct(pr[k], pr[k] - chg.get(k, 0.0)) if chg.get(k) else 0.0}
                        for k in ("petrol", "diesel", "kerosene") if k in pr}}
    sbp = (state.snap("sbp") or {}).get("usdpkr") or {}
    hist = sorted(((state.data.get("hist") or {}).get("usdpkr") or {}).items())
    if sbp.get("m2m"):
        prev = [v for k, v in hist if v and abs(v - sbp["m2m"]) > 1e-6]
        d["usd_inter"] = {"price": sbp["m2m"], "chg": _pct(sbp["m2m"], prev[-1]) if prev else None}
    try:
        om = (forex.open_market() or {}).get("USD")
    except Exception:  # noqa: BLE001
        om = None
    if om and om.get("sell"):
        hist_om = state.data.setdefault("pk_prices", {}).setdefault("om_usd", {})  # day -> open-market selling rate
        today = f"{now:%Y-%m-%d}"
        hist_om[today] = om["sell"]
        for k in sorted(hist_om)[:-10]:
            hist_om.pop(k)
        prev = [v for k, v in sorted(hist_om.items()) if k < today]
        d["usd_open"] = {"price": om["sell"], "chg": _pct(om["sell"], prev[-1]) if prev else None}
    return d


def daily_ok(d: dict | None) -> str:
    if not d:
        return "the price tables could not be read"
    if len(d.get("mandi") or []) < 6:
        return f"only {len(d.get('mandi') or [])} wholesale food prices"
    if len(d.get("global") or []) < 8:
        return f"only {len(d.get('global') or [])} global commodity prices"
    if not d.get("gold_tola"):
        return "no gold price"
    return ""


# --------------------------------------------------------------------- weekly: PBS SPI
SHORT = {
    "Cooking Oil DALDA or Other Similar Brand (SN), 5 Litre Tin": "Cooking oil, 5 litre tin",
    "Vegetable Ghee DALDA/HABIB 2.5 kg Tin": "Ghee, 2.5 kg tin",
    "Vegetable Ghee DALDA/HABIB or Other superior Quality 1 kg Pouch": "Ghee, 1 kg pouch",
    "Powdered Milk NIDO 390 gm Polybag": "Powdered milk, 390 g",
    "Salt Powdered (NATIONAL/SHAN) 800 gm Packet": "Salt, 800 g packet",
    "Chilies Powder NATIONAL 200 gm Packet": "Chilli powder, 200 g",
    "Tea Lipton Yellow Label 190 gm Packet": "Tea, Lipton 190 g",
    "Long Cloth 57\" Gul Ahmed/Al Karam": "Long cloth (per metre)",
    "Lawn Printed Gul Ahmed/Al Karam": "Printed lawn (per metre)",
    "Rice IRRI-6/9 (Sindh/Punjab)": "Rice, IRRI-6/9",
    "Rice Basmati Broken (Average Quality)": "Rice, Basmati broken",
    "Chicken Farm Broiler (Live)": "Chicken, live broiler",
    "Milk fresh (Un-boiled)": "Milk, fresh",
    "Electricity Charges for Q1": "Electricity, lowest slab",
    "Gas Charges for Q1": "Gas, lowest slab",
    "Wheat Flour Bag": "Wheat flour bag",
    "Toilet Soap LIFEBUOY 115 gm": "Toilet soap, 115 g",
    "Eggs Hen (Farm)": "Eggs (farm)", "Garlic (Lehsun)": "Garlic", "Bread plain (Small Size)": "Bread, small",
    "Pulse Gram": "Dal chana", "Pulse Mash (Washed)": "Dal mash (washed)", "Pulse Moong (Washed)": "Dal moong (washed)",
    "Pulse Masoor (Washed)": "Dal masoor (washed)", "Cooked Daal at Average Hotel": "Daal, hotel plate",
    "Cooked Beef at Average Hotel": "Beef, hotel plate", "Tea Prepared Ordinary": "Tea, cup",
    "Bananas (Kela) Local": "Bananas", "Sugar Refined": "Sugar", "Beef with Bone": "Beef with bone",
    "Curd (Dahi) Loose": "Yogurt (dahi)", "Mustard Oil": "Mustard oil", "Hi-Speed Diesel": "Diesel",
    "Petrol Super": "Petrol", "Firewood Whole": "Firewood", "Match Box": "Match box",
    "Telephone Call Charges": "Phone call", "Gents Sandal Bata": "Men's sandal (Bata)",
    "Gents Sponge Chappal Bata": "Men's chappal (Bata)", "Ladies Sandal Bata": "Women's sandal (Bata)",
    "Shirting": "Shirting (per metre)", "Georgette": "Georgette (per metre)",
    "Sufi Washing Soap 250 gm Cake": "Washing soap, 250 g",
    "Cigarettes Capstan 20'S Packet": "Cigarettes, Capstan 20s",
    "Energy Saver Philips 14 Watt": "Energy saver bulb, 14 W",
    "LPG 11.67 kg Cylinder": "LPG, 11.67 kg cylinder",
}
# SPI groups for the cards (by words in the item name)
GROUPS = [("Food", r"\b(?:flour|rice|bread|beef|mutton|chicken|milk|curd|egg|oil|ghee|banana|pulse|potato|onion|tomato|"
                   r"sugar|gur|salt|chil|garlic|tea|cooked|daal)"),
          ("Energy and fuel", r"electric|gas charges|firewood|petrol|diesel|lpg|energy saver|match"),
          ("Clothing, shoes and other", r"soap|cigarette|cloth|shirting|lawn|georgette|sandal|chappal|telephone"),
          ("Clothing, shoes and other", r".")]
GROUPS = [GROUPS[1], GROUPS[2], GROUPS[0], GROUPS[3]]  # non-food words first (toilet soap is not food)
GROUP_NAMES = ("Food", "Energy and fuel", "Clothing, shoes and other")


def _short(name: str) -> str:
    n = re.sub(r"\s+", " ", name.strip().replace("*", ""))
    if n in SHORT:
        return SHORT[n]
    n = re.sub(r"\s*\((Average Quality|Average)\)", "", n)
    return n[:1].upper() + n[1:]


def _unit(u: str) -> str:
    u = re.sub(r"\s+", " ", (u or "").strip())
    return {"Each": "each", "1 Kg": "per kg", "1 Ltr": "per litre", "1 Dozen": "per dozen", "Per Litre": "per litre",
            "1 mtr": "per metre", "Pair": "per pair", "Per Plate": "per plate", "Per Cup": "per cup",
            "Per Unit": "per unit", "MMBTU": "per mmBtu", "Per Minute": "per minute"}.get(
        u, ("per " + u.lower().replace("kg", "kg")) if u[:1].isdigit() else u.lower())


def spi_files(post_url: str) -> dict:
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(http().get(post_url, timeout=40).content, "lxml")
    out = {}
    for a in soup.find_all("a", href=True):
        h = a["href"]
        if re.search(r"SPI-Report.*\.xlsx$", h, re.I):
            out["report"] = h
        elif re.search(r"Anne(x|xure|xture)[-_ ].*\.xlsx$", h, re.I):  # "Annex_..." until Nov 2026, "SPI-Annexture_..." since
            out["annex"] = h
    return out


def parse_spi_report(data: bytes) -> list[dict]:
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True, read_only=True)
    items, seen = [], set()
    for ws in wb.worksheets[:3]:
        for r in ws.iter_rows(values_only=True):
            r = list(r) + [None] * 10
            if (isinstance(r[1], int) and isinstance(r[2], str) and all(isinstance(r[i], (int, float)) for i in (4, 5, 6))
                    and r[2].strip() not in seen):
                seen.add(r[2].strip())
                items.append({"name": r[2].strip(), "short": _short(r[2]), "unit": _unit(str(r[3] or "")),
                              "price": float(r[4]), "prev": float(r[5]), "year": float(r[6]),
                              "wow": _pct(r[4], r[5]) if r[5] else None, "yoy": _pct(r[4], r[6]) if r[6] else None})
    return items


def parse_spi_annex(data: bytes) -> list[dict]:
    """Appendix B: wheat, wheat flour (fine), fertilizer and cement bags, CNG; average of the reporting cities."""
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True, read_only=True)
    ws = next((w for w in wb.worksheets if "B" in w.title.upper().split("-")[-1]), None)
    if ws is None:
        return []
    want = {"Wheat": ("Wheat (grain)", "per 10 kg"), "Wheat Flour (Fine)": ("Wheat flour, fine", "per kg"),
            "Sona Urea": ("Urea, Sona", "per 50 kg bag"), "DIA Amun. Phosphate": ("DAP", "per 50 kg bag"),
            "Cement": ("Cement", "per 50 kg bag")}
    out, seen = [], set()
    for r in ws.iter_rows(values_only=True):
        r = list(r)
        if len(r) < 6 or not isinstance(r[1], str):
            continue
        name = r[1].strip()
        if name in want and name not in seen:
            vals = [v for v in r[2:] if isinstance(v, (int, float)) and v > 0]
            if name == "CNG":
                continue
            if len(vals) >= 3:
                seen.add(name)
                out.append({"short": want[name][0], "unit": want[name][1], "price": sum(vals) / len(vals),
                            "cities": len(vals)})
    return out


def weekly_data(post_url: str) -> dict | None:
    f = spi_files(post_url)
    if not f.get("report"):
        return None
    items = parse_spi_report(http().get(f["report"], timeout=60).content)
    extra = []
    if f.get("annex"):
        try:
            extra = parse_spi_annex(http().get(f["annex"], timeout=60).content)
        except Exception:  # noqa: BLE001
            log.warning("SPI annex could not be read", exc_info=True)
    if len(items) < 45:
        return None
    if not extra:
        log.warning("SPI annex: no city averages read (%s)", f.get("annex") or "no annex link found")
    return {"items": items, "extra": extra}


# --------------------------------------------------------------------- cards
def _chg_cell(ch, consumer: bool = False):
    """consumer=True for what households buy (inflation basket, food, fuel): a price rise is shown in red."""
    from .cards import _col
    if ch is None:
        return ("n/a", None)
    if abs(ch) < 0.05:
        return ("0.0%", None)
    return (f"{'▲' if ch > 0 else '▼'} {abs(ch):.1f}%", _col(-ch if consumer else ch))


def _week_date(x: str) -> str:
    m = re.search(r"(\d{1,2})-(\d{1,2})-(\d{4})", x)
    return x.replace(m[0], f"{datetime(int(m[3]), int(m[2]), int(m[1])):%-d %B %Y}") if m else x


def _head(s: str, d: dict) -> str:
    """Research-note headline for the daily prices card, from the day's own numbers."""
    f, g, u = (d.get("fuel") or {}).get("petrol"), d.get("gold_tola"), d.get("usd_inter")
    parts = ([f"gold Rs {g['price']:,.0f} a tola"] if g else []) + ([f"petrol Rs {f['price']:,.0f} a litre"] if f else []) + \
            ([f"the dollar Rs {u['price']:,.0f}"] if u and not (g and f) else [])
    return " and ".join(parts)[:1].upper() + " and ".join(parts)[1:] if parts else s


def _card(cfg, t1, t2, sub, blocks, head: str = "") -> bytes:
    """blocks: callables(card, y) -> y. Height fitted to the content (probe then draw)."""
    from .cards import Card, _style
    if _style(cfg) == "v3":
        from .notecard import prices
        try:
            date = _week_date(sub).split(" · ")
            return prices(cfg, "Pakistan Prices", head or f"{t1} {t2[:1].lower() + t2[1:]}",
                          next((x for x in date if any(c.isdigit() for c in x)), sub), blocks)
        except Exception:  # noqa: BLE001 - the old layout still works
            log.exception("research-note price card failed: old layout used")
    import matplotlib.pyplot as plt
    probe = Card(cfg, "commodity", height=9000)
    y = probe.title_block(t1, t2, sub)
    for b in blocks:
        y = b(probe, y)
    plt.close(probe.fig)
    c = Card(cfg, "commodity", height=max(1560, int(y + 172 + 20)))
    y = c.title_block(t1, t2, sub)
    for b in blocks:
        y = b(c, y)
    c.footer()
    return c.png()


def _grid(title, headers, rows, xs, aligns, right="", row_h=40):
    return lambda c, y: c.grid(y, title, headers, rows, xs, aligns, right_title=right, row_h=row_h, max_rows=40)


def _tiles(items, title=None, cols=3):
    return lambda c, y: c.tiles(y, items, title=title, cols=cols)


def _note(lines):
    return lambda c, y: c.highlights(y, lines, title="How to read", max_lines=8)


def daily_cards(cfg: dict, d: dict, day: datetime) -> list[bytes]:
    cday = datetime.strptime(d["com_day"], "%Y-%m-%d") if d.get("com_day") else day
    sub = f"{cday:%a %d %b %Y} · change on the previous market day"
    tiles = []
    if g := d.get("gold_tola"):
        tiles.append(("Gold, Rs per tola", f"Rs {g['price']:,.0f}", g["chg"]))
    if g := next((x for x in d["local"] if x["unit"] == "Rs per 10 grams"), None):
        tiles.append(("Gold, Rs per 10 grams", f"Rs {g['price']:,.0f}", g["chg"]))
    for lab in ("Gold", "Silver"):
        if g := next((x for x in d["global"] if x["label"] == lab), None):
            tiles.append((f"{lab}, $ per ounce", f"${_fmt(g['price'])}", g["chg"]))
    f = d.get("fuel") or {}
    for k, lab in (("petrol", "Petrol"), ("diesel", "Diesel")):
        if k in f:
            tiles.append((f"{lab}, Rs per litre", f"Rs {f[k]['price']:,.2f}", f[k]["chg"], True))
    if u := d.get("usd_inter"):
        tiles.append(("US dollar, interbank", f"Rs {u['price']:,.2f}", u["chg"]))
    if u := d.get("usd_open"):
        tiles.append(("US dollar, open market", f"Rs {u['price']:,.2f}", u["chg"]))
    farm = []
    if c := d.get("cotton"):
        farm.append(["Cotton, KCA spot", "Rs per maund (37.3 kg)", f"{c['price']:,.0f}", _chg_cell(c["chg"])])
    for x in d["local"]:
        if "PMEX" in x["label"]:
            farm.append([x["label"], x["unit"], f"{x['price']:,.0f}", _chg_cell(x["chg"])])
    if "kerosene" in f:
        farm.append(["Kerosene (PSO)", "Rs per litre", f"{f['kerosene']['price']:,.2f}", _chg_cell(f["kerosene"]["chg"], True)])
    hd, xs, al = ["Item", "Unit", "Price", "Change"], [30, 400, 800, 970], ["left", "left", "right", "right"]
    fuel_note = (f"Fuel: PSO list effective {datetime.strptime(f['effective'], '%Y-%m-%d'):%d %b}, change since the "
                 "previous list." if f.get("effective") else "")
    c1 = _card(cfg, "Pakistan", "Prices today", sub,
               [_tiles(tiles, "Gold, fuel and the rupee"), _grid("Crops and fuel", hd, farm, xs, al, "RUPEES"),
                _note([x for x in ("Gold: Karachi rate published by Business Recorder (Karachi Stocks). Shops may add "
                                   "making charges.", fuel_note,
                                   "Rupee: SBP interbank (weighted average) and forex.pk open market selling rate.") if x])],
               head=_head("Pakistan prices today", d))
    mand = [[x["label"], x["unit"],
             (f"{x['lo']:,.0f}-{x['hi']:,.0f}" if round(x["lo"]) != round(x["hi"]) else f"{x['hi']:,.0f}"),
             _chg_cell(x["chg"], True), _chg_cell(x["month"], True)] for x in d["mandi"]]
    notes = ["Wholesale prices, low to high, turned into rupees per kg from the per 100 kg quote. Shop prices "
             "are higher.", "Week and month: middle of the range against a week and a month earlier."]
    if d.get("mandi_stale"):
        notes.append("Left out (no change reported in over 2 months): " + "; ".join(d["mandi_stale"]) + ".")
    c2 = _card(cfg, "Wholesale food", "Prices", f"Lahore Akbari Mandi · {day:%a %d %b %Y}",
               [_grid("Food staples, wholesale", ["Item", "Unit", "Price", "Week", "Month"], mand,
                      [30, 400, 720, 850, 970], ["left", "left", "right", "right", "right"], "RUPEES", row_h=36),
                lambda c, y: c.highlights(y, notes, title="How to read", max_lines=8)], head="Wholesale food prices in Lahore")
    glob = [[x["label"], x["unit"], _fmt(x["price"]), _chg_cell(x["chg"])] for x in d["global"]]
    c3 = _card(cfg, "Global", "Commodities", sub,
               [_grid("Energy, metals and crops", hd, glob, xs, al, "CLOSE", row_h=38),
                _note(["Oil feeds Pakistan's import bill and petrol prices; cotton, wheat and soybean feed textile and "
                       "food costs; gold and silver move the local bullion rate."])])
    return [c1, c2, c3]


def weekly_cards(cfg: dict, w: dict, week: str, spi: dict | None) -> list[bytes]:
    items = w["items"]
    hd = ["Item", "Unit", "Price (Rs)", "Week", "Year"]
    xs, al = [30, 470, 720, 850, 970], ["left", "left", "right", "right", "right"]
    by = {g: [] for g in GROUP_NAMES}
    for it in items:
        g = next(g for g, rx in GROUPS if re.search(rx, it["name"], re.I))
        by[g].append(it)
    row = lambda it: [it["short"], it["unit"], _fmt(it["price"]), _chg_cell(it["wow"], True), _chg_cell(it["yoy"], True)]  # noqa: E731
    sub = f"Week ended {week} · national average of 17 cities · PBS"
    head = []
    if spi and spi.get("wow") is not None:
        head.append(f"SPI (51 items) {spi.get('index', 0):,.2f}, {spi['wow']:+.2f}% on the week.")
    up = sorted([i for i in items if (i["wow"] or 0) > 0], key=lambda i: -i["wow"])[:3]
    dn = sorted([i for i in items if (i["wow"] or 0) < 0], key=lambda i: i["wow"])[:3]
    if up:
        head.append("Up most: " + ", ".join(f"{i['short']} {i['wow']:+.1f}%" for i in up) + ".")
    if dn:
        head.append("Down most: " + ", ".join(f"{i['short']} {i['wow']:+.1f}%" for i in dn) + ".")
    food = by["Food"]
    c1 = _card(cfg, "Inflation basket", "Food", sub,
               [lambda c, y: c.highlights(y, head, title="This week", max_lines=4),
                _grid(f"Food ({len(food)} items)", hd, [row(i) for i in food], xs, al, "CHANGE", row_h=34)],
               head=(f"Household prices {'rose' if spi['wow'] > 0 else 'fell'} {abs(spi['wow']):.2f}% this week"
                     if spi and spi.get("wow") else "Household prices this week"))
    rest = [("Energy and fuel", by["Energy and fuel"]), ("Clothing, shoes and other", by["Clothing, shoes and other"])]
    blocks = [_grid(f"{t} ({len(v)} items)", hd, [row(i) for i in v], xs, al, "CHANGE", row_h=34) for t, v in rest if v]
    if w.get("extra"):
        blocks.append(_grid("Farm and building (city average)", ["Item", "Unit", "Price (Rs)"],
                            [[e["short"], e["unit"], _fmt(e["price"])] for e in w["extra"]],
                            [30, 470, 970], ["left", "left", "right"], "THIS WEEK", row_h=34))
    blocks.append(_note(["Week: against the previous week. Year: against the same week a year ago. Red = dearer, green = cheaper.",
                         "Source: Pakistan Bureau of Statistics, Sensitive Price Indicator."]))
    c2 = _card(cfg, "Inflation basket", "Energy, clothing, other", sub, blocks, head="Fuel, clothing and building prices this week")
    return [c1, c2]


# --------------------------------------------------------------------- text (caption + WhatsApp copy)
def _c(ch) -> str:
    return "" if ch is None else f" ({ch:+.1f}%)"


def daily_text(d: dict, day: datetime) -> str:
    cday = datetime.strptime(d["com_day"], "%Y-%m-%d") if d.get("com_day") else day
    L = [f"<b>Pakistan prices · {cday:%a %d %b %Y}</b>"]
    if g := d.get("gold_tola"):
        L.append(f"Gold: Rs {g['price']:,.0f} per tola{_c(g['chg'])}")
    for lab in ("Gold", "Silver"):
        if g := next((x for x in d["global"] if x["label"] == lab), None):
            L.append(f"{lab} world: ${_fmt(g['price'])} an ounce{_c(g['chg'])}")
    f = d.get("fuel") or {}
    if "petrol" in f and "diesel" in f:
        L.append(f"Petrol Rs {f['petrol']['price']:,.2f}, diesel Rs {f['diesel']['price']:,.2f} a litre")
    if u := d.get("usd_inter"):
        L.append(f"Dollar: Rs {u['price']:,.2f} interbank" + (f", Rs {d['usd_open']['price']:,.2f} open market"
                                                              if d.get("usd_open") else ""))
    if c := d.get("cotton"):
        L.append(f"Cotton: Rs {c['price']:,.0f} a maund{_c(c['chg'])}")
    for lab in ("Brent crude",):
        if g := next((x for x in d["global"] if x["label"] == lab), None):
            L.append(f"Brent oil: ${g['price']:,.2f} a barrel{_c(g['chg'])}")
    mv = sorted([x for x in d["mandi"] if x["chg"] is not None and abs(x["chg"]) >= 1], key=lambda x: -abs(x["chg"]))[:3]
    if mv:
        L.append("Wholesale food, on the week: " + ", ".join(f"{x['label']} {x['chg']:+.1f}%" for x in mv))
    L.append("Full lists in the cards. Source: Business Recorder (Karachi Stocks), PSO, SBP, forex.pk.")
    return "\n".join(L)


def weekly_text(w: dict, week: str, spi: dict | None) -> str:
    items = w["items"]
    L = [f"<b>Inflation basket · week ended {week}</b>"]
    if spi and spi.get("wow") is not None:
        L.append(f"SPI {spi['wow']:+.2f}% on the week ({len(items)} items, 17 cities).")
    up = sorted([i for i in items if (i["wow"] or 0) > 0], key=lambda i: -i["wow"])[:4]
    dn = sorted([i for i in items if (i["wow"] or 0) < 0], key=lambda i: i["wow"])[:4]
    if up:
        L.append("Dearer: " + ", ".join(f"{i['short']} {i['wow']:+.1f}%" for i in up))
    if dn:
        L.append("Cheaper: " + ", ".join(f"{i['short']} {i['wow']:+.1f}%" for i in dn))
    key = {"Wheat flour bag": "Flour 20 kg", "Sugar": "Sugar", "LPG, 11.67 kg cylinder": "LPG cylinder",
           "Eggs (farm)": "Eggs dozen", "Chicken, live broiler": "Chicken kg", "Milk, fresh": "Milk litre"}
    got = [f"{v} Rs {i['price']:,.0f}" for k, v in key.items() for i in items if i["short"] == k]
    if got:
        L.append("Prices: " + ", ".join(got))
    L.append("Source: Pakistan Bureau of Statistics.")
    return "\n".join(L)


# --------------------------------------------------------------------- runner hook
def run(now: datetime, state, cfg: dict, sender) -> None:
    conf = cfg.get("pk_prices") or {}
    if not conf.get("enabled", True):
        return
    st = state.data.setdefault("pk_prices", {})
    wa = (cfg.get("brand") or {}).get("whatsapp_copy", "important") != "off"
    from .style import to_whatsapp

    # weekly basket: once per SPI release we have read
    spi = state.snap("spi") or {}
    if conf.get("weekly", True) and spi.get("post") and spi.get("week") and st.get("spi_week") != spi["week"]:
        if st.get("spi_try") != spi["week"] or now.timestamp() - st.get("spi_try_at", 0) > 3600:
            st["spi_try"], st["spi_try_at"] = spi["week"], now.timestamp()
            try:
                w = weekly_data(spi["post"])
            except Exception:  # noqa: BLE001
                log.warning("SPI basket could not be read", exc_info=True)
                w = None
            ended = datetime.strptime(spi["week"], "%d-%m-%Y")
            if w is None:
                st["spi_fails"] = st.get("spi_fails", 0) + 1
                if st["spi_fails"] == 3:
                    sender.send_admin(f"<b>Inflation basket:</b> the PBS SPI workbook for the week ended "
                                      f"{esc(spi['week'])} could not be read 3 times; card not posted.")
            elif (now.replace(tzinfo=None) - ended).days > 8:
                st["spi_week"] = spi["week"]  # an old release: record it, do not post
            else:
                week = f"{ended:%d %b %Y}"
                cards = weekly_cards(cfg, w, week, spi)
                text = weekly_text(w, week, spi)
                if sender.send_album(cards, text, name="spi_basket"):
                    st["spi_week"], st["spi_fails"] = spi["week"], 0
                    if wa and sender.admin:
                        sender.send_admin_plain("WhatsApp-ready copy (long-press, copy, paste):\n\n" + to_whatsapp(text, cfg))

    # daily prices: weekdays + Saturday, after daily_after, when a new market day is in the tables
    if not conf.get("daily", True) or now.weekday() == 6:
        return
    after = conf.get("daily_after", "11:00")
    if f"{now:%H:%M}" < after or f"{now:%H:%M}" > conf.get("daily_until", "21:00"):
        return
    if now.timestamp() - st.get("checked", 0) < int(conf.get("every_minutes", 30)) * 60:
        return
    st["checked"] = now.timestamp()
    try:
        d = daily_data(now, state)
    except Exception:  # noqa: BLE001
        log.warning("Pakistan prices could not be read", exc_info=True)
        d = None
    day = (d or {}).get("mandi_day")
    if not day or day == st.get("day"):
        return
    why = daily_ok(d)
    if why:
        if st.get("bad_day") != day:
            st["bad_day"] = day
            sender.send_admin(f"<b>Pakistan prices:</b> not posted for {esc(day)}: {esc(why)}.")
        return
    if d["problems"]:
        log.info("pk prices: left out %s", "; ".join(d["problems"]))
    dt = datetime.strptime(day, "%Y-%m-%d")
    text = daily_text(d, dt)
    if sender.send_album(daily_cards(cfg, d, dt), text, name="pk_prices"):
        st["day"] = day
        if wa and sender.admin:
            sender.send_admin_plain("WhatsApp-ready copy (long-press, copy, paste):\n\n" + to_whatsapp(text, cfg))
