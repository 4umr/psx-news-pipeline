"""Trial register: how many ideas we have tested, and which results still stand once that is taken into account
(Umer, 9 Dec 2026: "what and how can you improve the accuracy"). Idea: Bailey and Lopez de Prado, "The Deflated
Sharpe Ratio" and "The Probability of Backtest Overfitting": when many ideas are tried, the best looking one is
inflated, so the bar for 'real' must rise with the number of trials.

Method used here (simple, stated): Sidak correction. With N independent trials and a 5% chance of at least one
false find, each result must reach a two-sided p-value of 1-(0.95)^(1/N), i.e. a t-statistic of about 3.3 for
N = 100, 3.6 for N = 200 and 3.9 for N = 400. Results that overlap in time (60-session returns measured daily) are
counted with their plain t-statistics, which already flatters them; the real bar is a little higher.

N is an ESTIMATE, not a count: the notes list well over 150 tested ideas (price patterns, results rules, factors,
event studies, chart patterns, volume, dividends, smart money, nowcast), most of them failures that were reported.
Only t-statistics written down in the notes are used; a rule without one is marked 'not recorded' and must be
re-tested before it is trusted (the scratch scripts were not kept).
Run: python -m pipeline.trials"""
from __future__ import annotations

from statistics import NormalDist

N_ESTIMATES = (100, 200, 400)

# name, what was found, t (as recorded, None = not recorded), source note, live in the pipeline?
REGISTER = [
    ("Earnings growth, best fifth (factor test)", "+8.8% a year, 14 of 16 years", 3.67, "docs/history.md, plan factor test", True),
    ("Momentum 12-1, best fifth", "+4.7% a year", 1.70, "docs/history.md, plan factor test", True),
    ("Cheap P/E, best fifth", "+1.2% a year", 0.3, "docs/history.md, plan factor test (no edge)", False),
    ("Core growth 20 stocks, quarterly", "+5.7% a year, 14 of 17 years", 1.81, "docs/history.md", True),
    ("Core growth 20 stocks, monthly", "+7.0% a year", 2.30, "docs/history.md", False),
    ("Core growth, top 60 liquid", "+7.3% a year", 2.85, "docs/history.md", False),
    ("Dividend capture at ex-date", "+0.4% vs similar", 2.1, "docs/history.md research round 3 (under the cost bar)", False),
    ("Run-up before results", "+1.6% over 60 sessions", 1.0, "docs/history.md research round 3 (design half)", False),
    ("Peer spillover warning", "-0.6% over 10 sessions", -2.6, "docs/history.md research round 3 (weak warning)", True),
    ("Underdog: 3-year price floor", "-2.2% over 60 sessions", -3.4, "docs/history.md underdog tests (warning, info only)", False),
    # t-statistic NOT in the notes (an estimate is given and marked): the headline live rules
    ("Conviction Stack grade A", "+14.6% over 60 sessions, n 74, 11 of 13 years", None,
     "docs/history.md Conviction Stack; t estimated below from n 74 and a 19.9% spread of 60-session excess returns", True),
    # t as stored by the 2018-2026 backtest (pipeline/swing_stats.json, daily means); re-run 9 Dec 2026 on 2011-2026
    # (research/validation/results_rules.py): 2011-17 = data the rules never saw
    ("Results momentum (EPS +50%, up 3%)", "2018-26 +5.9% (n 197); 2011-17 out of sample -4.3% (n 41)", 2.32,
     "swing_stats.json; research/validation/results_rules.out", True),
    ("Results reaction (up 5% on results day)", "2018-26 +4.8% (n 353); 2011-17 out of sample +4.2% (n 38, t 0.8)", 2.08,
     "swing_stats.json; research/validation/results_rules.out", True),
    ("Earnings acceleration", "2018-26 +2.9% (n 188); 2011-17 out of sample -0.5% (n 24)", 2.22,
     "swing_stats.json; research/validation/results_rules.out", True),
    ("Conviction A, re-run 2011-26 (Rs 2m floor)", "+16.0% (n 66, t 3.2 daily / 3.8 monthly); 2011-17 +19.5% (n 8); "
     "without the 5 best +6.9%", 3.24, "research/validation/results_rules.out", True),
    ("Good business below book value (P/B <= 0.8)", "2.5x typical over 5 years, lost money 3%", None,
     "9 Dec five-year study", False),
]
ESTIMATED_T = {"Conviction Stack grade A": 14.6 / (19.9 / 74 ** 0.5)}   # mean / (sd / sqrt n)


def threshold(n_trials: int, alpha: float = 0.05) -> float:
    """Two-sided t needed for one result to stay significant after n_trials tries (Sidak)."""
    p = 1 - (1 - alpha) ** (1 / n_trials)
    return NormalDist().inv_cdf(1 - p / 2)


def table() -> str:
    cuts = {n: threshold(n) for n in N_ESTIMATES}
    out = [f"Bar for a result to survive {', '.join(f'{n} trials: t >= {t:.2f}' for n, t in cuts.items())}", ""]
    out.append(f"{'rule':46s} {'found':44s} {'t':>6s}  {'N=100':>6s} {'N=200':>6s} {'N=400':>6s}  live")
    for name, found, t, _src, live in REGISTER:
        est = t is None and name in ESTIMATED_T
        tv = ESTIMATED_T[name] if est else t
        cells = ["  n/a "] * 3 if tv is None else [("  YES " if abs(tv) >= c else "   no ") for c in cuts.values()]
        shown = "none" if tv is None else (f"{tv:.1f}~" if est else f"{tv:.2f}")
        out.append(f"{name[:46]:46s} {found[:44]:44s} {shown:>6s}  {cells[0]} {cells[1]} {cells[2]}  {'yes' if live else ''}")
    out += ["", "~ = estimated here from the recorded n and the measured spread, not a recorded test statistic.",
            "n/a = the notes did not keep a t-statistic: re-test before trusting. 'live' = used in the pipeline today."]
    return "\n".join(out)


if __name__ == "__main__":
    print(table())
