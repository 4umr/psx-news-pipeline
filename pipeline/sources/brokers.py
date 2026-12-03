"""Broker research notes, as listed publicly on KSE Alert (ksealert.com/Research).

KSE Alert lists the daily notes of Pakistani brokerages (AHL, AKD, JS Global, BMA, Darson,
Taurus, Rafi, ...) with the broker's name, date, headline and a public PDF. We only use the
broker name, headline and link, always credited to the broker, never presented as our own.
"""
from __future__ import annotations

import re
from datetime import datetime

from ..common import http, log

URL = "https://ksealert.com/Research"


def reports() -> list[dict]:
    """[{date, broker, title, url, kind}] newest first ([] if the page can't be read)."""
    from bs4 import BeautifulSoup
    from ..common import BREAKER
    # Since about 28 Nov 2026 KSE Alert's Cloudflare answers GitHub's servers with 403 (it still answers home
    # connections). The 13:00 brief asked every minute for 5 hours. A refusal is respected: no new try for 6 hours.
    if BREAKER.paused(URL):
        return []
    try:
        r = http().get(URL, timeout=25)
        if r.status_code == 403:
            BREAKER.bad(URL, fails=1, pause=6 * 3600)
        r.raise_for_status()
    except Exception as e:  # noqa: BLE001
        log.warning("broker research list failed: %s", e)
        return []
    BREAKER.ok(URL)
    out = []
    for row in BeautifulSoup(r.content, "lxml").select("article.krch-row"):
        t = row.find("time")
        a = row.select_one("a.krch-title-link")
        en = row.select_one('span[data-content-lang="en"]')
        name = row.select_one(".krch-broker-name")
        if not (t and a and en and name):
            continue
        try:
            when = datetime.strptime(t.get("datetime", ""), "%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
        out.append({"date": when, "broker": re.sub(r"\s+", " ", name.get_text()).strip(),
                    "title": re.sub(r"\s+", " ", en.get_text()).strip(), "url": a.get("href", ""),
                    "kind": row.get("data-report-type", "")})
    log.info("broker research: %d notes listed", len(out))
    return out
