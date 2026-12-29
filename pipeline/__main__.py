"""Command line:

  python -m pipeline run                 one pass (what the scheduler calls)
  python -m pipeline run --dry-run       print messages instead of sending
  python -m pipeline auto                what the scheduler calls: fast loop in market hours, else one pass
  python -m pipeline loop --minutes 100  market-hours fast loop (light pass every minute, full every 5th)
  python -m pipeline brief morning       send a brief now (morning | close | week_ahead)
  python -m pipeline test                send a test message to Telegram
  python -m pipeline chats               list chats the bot can see (find channel id)
  python -m pipeline about               post the "About this channel" message (to pin)
  python -m pipeline portfolio --file holdings.csv --dry-run   portfolio review into out/portfolio
"""
from __future__ import annotations

import argparse
import logging
import sys

from .common import load_config, log


def main() -> None:
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")

    p = argparse.ArgumentParser(prog="pipeline")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--dry-run", action="store_true")
    lp = sub.add_parser("loop", help="market-hours fast loop: light pass every minute, full pass every 5th")
    lp.add_argument("--minutes", type=int, default=0, help="stop after this long (default: config chunk_minutes)")
    lp.add_argument("--dry-run", action="store_true")
    au = sub.add_parser("auto", help="the scheduler's command: fast loop inside market hours, one pass outside")
    au.add_argument("--minutes", type=int, default=0, help="stop after this long (the watchdog passes what is left)")
    au.add_argument("--dry-run", action="store_true")
    b = sub.add_parser("brief")
    b.add_argument("name", choices=["morning", "opening", "midday", "close", "results", "macro", "brokers", "week_ahead", "learn"])
    b.add_argument("--dry-run", action="store_true")
    tp = sub.add_parser("test")
    tp.add_argument("--admin-only", action="store_true", help="only message the private admin chat")
    sub.add_parser("chats")
    sub.add_parser("whereis", help="which chats the Telegram secrets point to (+ a test message)")
    ab = sub.add_parser("about")
    ab.add_argument("--dry-run", action="store_true")
    sw = sub.add_parser("swing", help="daily swing scanner after the close (admin chat only)")
    sw.add_argument("--dry-run", action="store_true")
    sw.add_argument("--force", action="store_true", help="scan again even if this session was already scanned")
    sw.add_argument("--weekly", action="store_true", help="Sunday public cards: mid & small caps + results week ahead")
    sw.add_argument("--calls", action="store_true", help="only the value swing calls + the calls file")
    sw.add_argument("--cycle", action="store_true", help="only the teacher's dividend cycle card + the calls file")
    sw.add_argument("--dividends", action="store_true", help="only the public Dividend Watch post (dividendwatch.py)")
    sw.add_argument("--preview", action="store_true", help="with --dividends or --compass: to the bot chat only")
    sw.add_argument("--compass", action="store_true", help="only the weekly Market Compass (marketcompass.py)")
    sw.add_argument("--engines", action="store_true", help="only the two-engine portfolio card + the calls file")
    sub.add_parser("site", help="build the data hub website into out/site")
    lb = sub.add_parser("lab", help="Research Lab experiment: AI one-month views on the top blue chips")
    lb.add_argument("--dry-run", action="store_true")
    lb.add_argument("--force", action="store_true")
    lb.add_argument("--symbols", default="", help="comma-separated; default config lab.symbols")
    lb.add_argument("--analyse", default="", help="any stock(s), comma-separated: full analysis now, always sent")
    lb.add_argument("--morning", action="store_true", help="pre-open message: last night's levels + what is new")
    lb.add_argument("--night", action="store_true", help="the levels message for the next session, sent at night")
    lb.add_argument("--record", action="store_true", help="our calls' live track record (run log + bot chat)")
    lb.add_argument("--wide", action="store_true", help="AI views on trial for the top 30 KSE-100 stocks (logged only)")
    lb.add_argument("--scorecard", action="store_true", help="monthly public scorecard of our calls (channel)")
    lb.add_argument("--zones", action="store_true", help="store the fair values and accumulation zones now (nothing is sent)")
    lb.add_argument("--value", action="store_true", help="Value Watch now: large shares far below our fair value (channel)")
    lb.add_argument("--preview", action="store_true", help="with --scorecard or --value: bot chat only")
    lb.add_argument("--month", default="", help="with --scorecard: YYYY-MM (default last month)")
    sh = sub.add_parser("sheets", help="fill the Google Sheets mirror (prices, market, company, calls, news)")
    sh.add_argument("--backfill", action="store_true", help="rewrite everything from 2016 (one time, ~1 hour)")
    sh.add_argument("--only", default="", help="comma-separated parts: prices,market,company,calls,news")
    es = sub.add_parser("eventstats", help="'What history says' after SBP decisions: --build (local data) or preview a card")
    es.add_argument("--build", action="store_true")
    es.add_argument("--move", default="cut", choices=["cut", "hike"])
    es.add_argument("--first", action="store_true")
    sub.add_parser("selftest", help="check every Research Lab formula and the data sources")
    pr = sub.add_parser("predict", help="prediction card (odds from history) for any stock, to the bot chat")
    pr.add_argument("symbols", help="one or more symbols, comma-separated (max 3)")
    pr.add_argument("--dry-run", action="store_true", help="write out/predict_SYM.png instead of sending")
    tc = sub.add_parser("trade", help="trade card (buy range, closing stop, targets) for any stock, to the bot chat")
    tc.add_argument("symbols", help="one or more symbols, comma-separated")
    tc.add_argument("--dry-run", action="store_true", help="write out/trade_SYM.png instead of sending")
    bk = sub.add_parser("brokers", help="broker track record: all brokers, one broker (JS, AHL, IGI) or one stock")
    bk.add_argument("what", nargs="?", default="", help="broker codes or symbols, comma-separated; empty = all brokers on one card")
    bk.add_argument("--dry-run", action="store_true", help="write out/broker_N.png instead of sending")
    pf = sub.add_parser("portfolio", help="portfolio review (holdings from --file, or the PORTFOLIO value the bot sends)")
    pf.add_argument("--file", default="", help="holdings: text, CSV or Excel file")
    pf.add_argument("--dry-run", action="store_true", help="write the report to out/portfolio instead of sending")
    rv = sub.add_parser("review", help="replay recent important headlines through the main-channel editor")
    rv.add_argument("--hours", type=float, default=36)
    so = sub.add_parser("sotd", help="Stock of the Day: pick today's company, build the report, post it")
    so.add_argument("--dry-run", action="store_true")
    so.add_argument("--preview", action="store_true", help="send to the admin chat only (not the channel)")
    so.add_argument("--symbol", default="", help="report on this company instead of the queue")
    rp = sub.add_parser("report", help="full research report on one stock with a plain-words front page (bot chat)")
    rp.add_argument("--symbol", required=True)
    rp.add_argument("--dry-run", action="store_true", help="write to out/report instead of sending")
    rl = sub.add_parser("reel", help="'PSX in 60 Seconds' vertical video from today's close (bot chat)")
    rl.add_argument("--dry-run", action="store_true", help="write out/reel.mp4 only")
    bt = sub.add_parser("backtest", help="test the swing rules on PSX history since 2018")
    bt.add_argument("--refresh", action="store_true", help="download the full history again")
    bt.add_argument("--send", action="store_true", help="send the report cards to the admin chat")
    bt.add_argument("--notify-changes", action="store_true", help="send the report only if a live rule's verdict changed")
    args = p.parse_args()

    if args.cmd == "sheets":
        from .sheets import run as sheets_run
        for line in sheets_run(load_config(), args.backfill, [x for x in args.only.split(",") if x] or None):
            print(line)
        return
    if args.cmd == "lab" and args.zones:
        from .zonewatch import manual as zones
        zones(load_config(), args.dry_run)
        return
    if args.cmd == "lab" and args.value:
        from .valuewatch import manual
        manual(load_config(), args.dry_run, args.preview)
        return
    if args.cmd == "lab" and args.scorecard:
        from .scorecard import run as scorecard
        scorecard(load_config(), args.dry_run, args.preview, args.month)
        return
    if args.cmd == "lab" and args.record:
        from .record import run as record
        record(args.dry_run)
        return
    if args.cmd == "lab" and args.wide:
        from .lab import wide
        wide(load_config(), args.dry_run, args.force)
        return
    if args.cmd == "lab" and (args.morning or args.night):
        from .lab import night
        night(load_config(), args.dry_run, args.force, today_=args.morning)
        return
    if args.cmd == "lab":
        from .lab import run as lab
        on_demand = [x.strip().upper() for x in args.analyse.replace(" ", ",").split(",") if x.strip()]
        syms = on_demand or [x.strip().upper() for x in args.symbols.split(",") if x.strip()]
        lab(load_config(), args.dry_run, args.force, syms or None, only=bool(on_demand))
        return
    if args.cmd == "portfolio":
        from pathlib import Path

        from .pf import holdings, run as portfolio
        text = None
        if args.file:
            f = Path(args.file)
            text = holdings.from_file(f.name, f.read_bytes())
        sys.exit(0 if portfolio(load_config(), text, args.dry_run) else 1)
    if args.cmd == "reel":
        from . import reel
        from .state import State
        reel.run(load_config(), send=not args.dry_run, state=State(), dry=args.dry_run)
        return
    if args.cmd == "predict":
        from . import analysis, predict
        from .state import State
        cfg = load_config()
        analysis.init(State(), cfg)
        predict.run(cfg, [x for x in args.symbols.split(",") if x.strip()], args.dry_run)
        return
    if args.cmd == "brokers":
        from . import brokercalls
        brokercalls.run(load_config(), args.dry_run, args.what)
        return
    if args.cmd == "trade":
        from . import tradecard
        from .common import ROOT, now_pkt
        from .telegram import Sender
        snd, now = Sender(args.dry_run), now_pkt()
        for sym in [x for x in args.symbols.upper().replace(" ", ",").split(",") if x][:5]:
            png, cap, _ = tradecard.build(sym, now)
            if args.dry_run and png:
                (ROOT / "out").mkdir(exist_ok=True)
                (ROOT / "out" / f"trade_{sym}.png").write_bytes(png)
                print(cap)
            elif png:
                snd.send_admin_photo(png, cap, name=f"trade_{sym}")
                log.info("trade card %s sent", sym)
            else:
                snd.send_admin(cap)
                log.info("trade card %s: no card, text sent", sym)
        return
    if args.cmd == "eventstats":
        from . import cards, eventstats
        from .common import ROOT, now_pkt
        if args.build:
            eventstats.build()
        spec, text = eventstats.rate_card(load_config(), args.move, args.first, now_pkt())
        (ROOT / "out").mkdir(exist_ok=True)
        (ROOT / "out" / f"history_{args.move}.png").write_bytes(cards.alert_card(load_config(), spec, now_pkt(), None))
        print(text)
        return
    if args.cmd == "selftest":
        from .selftest import run as selftest
        sys.exit(1 if selftest() else 0)
    if args.cmd == "review":
        from .review import run as review
        review(load_config(), args.hours)
        return
    if args.cmd in ("swing", "backtest", "site", "sotd", "report"):
        cfg = load_config()
        if args.cmd == "report":
            from . import analysis, deepreport
            from .state import State
            analysis.init(State(), cfg)
            deepreport.run(cfg, args.symbol, args.dry_run)
        elif args.cmd == "sotd":
            from . import analysis, sotd
            from .state import State
            analysis.init(State(), cfg)  # shares the news pipeline's daily AI budget counter when present
            sotd.run(cfg, args.dry_run, args.symbol.strip().upper() or None, args.preview)
        elif args.cmd == "site":
            from .site import build
            build(cfg)  # raises on bad data: the workflow then keeps the previous site online
        elif args.cmd == "swing":
            from .swing import calls_only, compass_only, cycle_only, dividends_only, engines_only, scan, weekly
            if args.compass:
                compass_only(cfg, args.dry_run, args.preview, True)
            elif args.dividends:
                dividends_only(cfg, args.dry_run, args.preview)
            elif args.cycle:
                cycle_only(cfg, args.dry_run)
            elif args.calls:
                calls_only(cfg, args.dry_run)
            elif args.engines:
                engines_only(cfg, args.dry_run)
            elif args.weekly:
                weekly(cfg, args.dry_run, args.force)
                compass_only(cfg, args.dry_run)
            else:
                scan(cfg, args.dry_run, args.force)
        else:
            from . import backtest
            from .cards import backtest_cards
            from .common import ROOT
            before = backtest.load_stats()
            summary, _ = backtest.run(cfg, args.refresh)
            changes = backtest.verdict_changes(before, backtest.load_stats())
            pngs = backtest_cards(cfg, summary, backtest.load_stats())
            try:  # portfolio test of the live idea rules (a failure here must not stop the re-test)
                from . import portfolio
                from .cards import portfolio_card
                pngs.insert(1, portfolio_card(cfg, portfolio.run(cfg)))
            except Exception:  # noqa: BLE001
                log.exception("portfolio test failed")
            out = ROOT / "out" / "backtest"
            for i, png in enumerate(pngs, 1):
                (out / f"report_{i}.png").write_bytes(png)
            from .cards import education_card
            (out / "education.png").write_bytes(education_card(cfg, summary, backtest.load_stats()))
            print(f"Report: {len(pngs)} cards + education.png in {out}")
            from .telegram import Sender
            if args.send or (args.notify_changes and changes):
                s = Sender()
                if changes:
                    s.send_admin("<b>Swing rules re-test: verdicts changed</b>\n" + "\n".join(changes) +
                                 "\n\nThe scanner follows the new verdicts automatically.")
                for i, png in enumerate(pngs, 1):
                    s.send_admin_photo(png, "Swing rules backtest" if i == 1 else "", name=f"backtest_{i}")
            print("Verdict changes: " + ("; ".join(changes) if changes else "none"))
        return

    from .runner import run_once
    from .telegram import Sender, find_chats

    cfg = load_config()
    if args.cmd == "run":
        run_once(cfg, args.dry_run)  # never raises: errors are contained and reported privately
    elif args.cmd == "brief":
        run_once(cfg, args.dry_run, force_brief=args.name)
    elif args.cmd in ("loop", "auto"):
        import logging as _logging
        import os as _os
        import signal as _signal

        from .runner import loop_wanted, run_loop, set_continue

        def _stop(*_a):  # the watchdog (or GitHub) asks us to stop: finish through the normal save path
            raise KeyboardInterrupt
        _signal.signal(_signal.SIGTERM, _stop)
        if args.cmd == "loop" or loop_wanted(cfg):
            run_loop(cfg, args.dry_run, args.minutes or None)
        else:  # loop switched off (or outside market hours with always_on: false): one pass, no next job
            run_once(cfg, args.dry_run)
            set_continue(False)
        # a source thread that hung was abandoned, not joined: exit now instead of waiting for it at shutdown
        _logging.shutdown()
        _os._exit(0)
    elif args.cmd == "test":
        s = Sender()
        if s.dry:
            print("TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID not set (.env or environment).")
            sys.exit(1)
        ok = True
        if not args.admin_only:
            ok = s.send("✅ Test message from your PSX News Pipeline.")
            print("Channel: sent!" if ok else "Channel: FAILED — check the token, chat id, and that the bot is an admin of the channel.")
        if s.admin:
            a = s.send_admin("✅ Private admin alerts are working. Health warnings and WhatsApp-ready copies will arrive here.")
            print("Admin chat: sent!" if a else "Admin chat: FAILED — message your bot once from your own account, then check the id.")
            ok &= a
        else:
            print("Admin chat: not configured (TELEGRAM_ADMIN_CHAT_ID).")
            ok = ok and not args.admin_only
        sys.exit(0 if ok else 1)
    elif args.cmd == "chats":
        find_chats()
    elif args.cmd == "whereis":
        from .telegram import where_is
        where_is()
    elif args.cmd == "about":
        from .runner import about_text
        ok = Sender(args.dry_run).send(about_text(cfg))
        sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
