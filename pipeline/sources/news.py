"""News collectors: RSS feeds and Google News searches."""
from __future__ import annotations

import calendar
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import datetime, timezone
from urllib.parse import quote_plus

import feedparser

from ..common import BREAKER, NewsItem, clean_ws, http, log, strip_source_suffix


def _entry_time(e) -> datetime | None:
    for k in ("published_parsed", "updated_parsed"):
        t = e.get(k)
        if t:
            return datetime.fromtimestamp(calendar.timegm(t), tz=timezone.utc)
    return None


# per RSS feed in this run: {url: (name, items, newest publication time)}; the runner keeps a history so a feed that
# silently stops (The News business feed: nothing new from 29 May to 20 Nov 2026) shows up in the daily self-audit
FEED_STATS: dict[str, tuple[str, int, float | None]] = {}


def _fetch_feed(name: str, url: str, pk: bool, official: bool, google: bool = False) -> list[NewsItem]:
    if BREAKER.paused(url):  # failed 3 times in a row: left alone for 30 minutes (ARY 502s on 27 Nov held every pass)
        if not google:
            FEED_STATS[url] = (name, 0, None)
        return []
    try:
        r = http().get(url, timeout=(8, 20))
        r.raise_for_status()
    except Exception as e:  # noqa: BLE001
        log.warning("feed %s failed: %s", name, str(e)[:160])
        BREAKER.bad(url)
        if not google:
            FEED_STATS[url] = (name, 0, None)
        return []
    BREAKER.ok(url)
    parsed = feedparser.parse(r.content)
    items = []
    for e in parsed.entries:
        title = clean_ws(e.get("title", ""))
        if not title:
            continue
        source = name
        if google:
            title, suffix = strip_source_suffix(title)
            src = e.get("source", {})
            source = (src.get("title") if isinstance(src, dict) else None) or suffix or "Google News"
        summary = "" if google else clean_ws(e.get("summary", ""))
        if "<" in summary:  # strip HTML from summaries
            from bs4 import BeautifulSoup
            summary = clean_ws(BeautifulSoup(summary, "lxml").get_text(" "))
        items.append(NewsItem(title=title, url=e.get("link", ""), source=source,
                              published=_entry_time(e), summary=summary[:400],
                              pk=pk, official=official))
    if not google:
        newest = max((i.published.timestamp() for i in items if i.published), default=None)
        FEED_STATS[url] = (name, len(items), newest)
    return items


def google_news_url(query: str) -> str:
    return (f"https://news.google.com/rss/search?q={quote_plus(query + ' when:1d')}"
            "&hl=en-PK&gl=PK&ceid=PK:en")


def collect(cfg: dict, google: bool = True, limit: int = 60) -> list[NewsItem]:
    """All RSS feeds, plus the Google News searches unless google=False (the fast loop's light passes
    skip them: Google rate-limits searches repeated every minute; the full pass still runs them)."""
    jobs = []
    for f in cfg.get("feeds", []):
        jobs.append((f["name"], f["url"], bool(f.get("pk")), bool(f.get("official")), False))
    for q in cfg.get("google_news", []) if google else []:
        jobs.append((f"GN:{q[:30]}", google_news_url(q), False, False, True))
    out: list[NewsItem] = []
    ex = ThreadPoolExecutor(max_workers=10)
    futs = {ex.submit(_fetch_feed, *j): j for j in jobs}
    done, late = wait(futs, timeout=limit)
    for f in futs:  # in the configured order
        if f in done and not f.exception():
            out.extend(f.result())
    for f in late:  # a slow site never holds up the pass: skipped now, counted against its breaker
        name, url = futs[f][0], futs[f][1]
        log.warning("feed %s too slow (over %ds): skipped this pass", name, limit)
        BREAKER.bad(url)
        if not futs[f][4]:
            FEED_STATS[url] = (name, 0, None)
    ex.shutdown(wait=False, cancel_futures=True)
    log.info("news: %d raw items from %d sources%s", len(out), len(jobs), f" ({len(late)} too slow)" if late else "")
    return out
