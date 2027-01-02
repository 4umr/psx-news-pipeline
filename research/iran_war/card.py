"""Two-page explainer: the strikes of 2 January 2027 and what PSX did in the 2026 war. Figures from study*.out. Writes out/iran/."""
import os
import sys
import yaml
sys.path.insert(0, ".")
from pipeline.notecard import Note  # noqa: E402
cfg = yaml.safe_load(open("config.yaml")); O = "out/iran/"; os.makedirs(O, exist_ok=True)
D = "Saturday 2 January 2027, 7:45 pm"; K = "Iran strikes explained"
p = lambda v: (f"{v:+.1f}%", v)  # noqa: E731
q = Note(cfg, K, D); q.h1("The Iran war is back, and Gulf oil supply is already disrupted")
q.para("US and Israeli strikes that began last night continue. At tonight's press conference Trump called them bigger than last year's opening attack. No ceasefire had been announced by 7:45 pm.", 27)
q.points("Confirmed or officially stated", [
    "Oil and gas: QatarEnergy has shut port operations at Ras Laffan and Mesaieed, and Iraq's crude loading is suspended. Iran says the Strait of Hormuz is closed. Pakistan buys LNG from Qatar.",
    "Gulf: missile debris killed 12 in Riyadh and one person in Dubai. Iraq reports at least 42 killed in strikes there.",
    "Pakistan condemned both the strikes on Iran and Iran's attacks on Gulf states, and offered to mediate."], 26)
q.points("Not confirmed. Please do not forward as fact", [
    "That Supreme Leader Mojtaba Khamenei is dead. Israeli officials told the New York Times they believe he is. Iran's foreign minister says he is alive.",
    "That refineries in Saudi Arabia and the UAE were hit. Iran claims it. We found no confirmation from either country.",
    "The final death toll in Iran. Iranian media now say at least 161."], 26)
q.exhibit("Dates to watch", "Pakistan time")
q.table(["When", "What"], [
    ("Every day", "Do Qatar's ports and Iraq's loading restart?"),
    ("Sunday 3 January", "New US Congress sits, wants a vote to end the war"),
    ("Monday, about 4 am", "Oil trading reopens. Brent last closed at $90.33"),
    ("Monday morning", "PSX opens. KSE-100 last closed at 168,813"),
    ("Thursday 7 January", "Petrol levy deal with refineries ends"),
    ("Monday 25 January", "State Bank interest rate decision")], [33, 67], "ll")
q.source("CNN, New York Times, Bloomberg, OilPrice, Saudi civil defence, Arab News, Clash Report (Brent). This is a moving story: check the time on this card.")
open(O + "card-1.png", "wb").write(q.png("1 of 2"))

q = Note(cfg, K, D); q.h1("Sell on Monday? Buy refineries? What the last war showed")
q.para("The war began on Saturday 28 February 2026. PSX opened on Monday 2 March and the KSE-100 fell 9.6%, its worst day of the year. Then:", 27)
q.exhibit("Change from the last close before the war", "2026")
q.table(["", "Day 1", "1 week", "4 weeks"], [
    ("KSE-100", p(-9.6), p(-6.3), p(-11.5)), ("Oil and gas producers", p(-8.5), p(.3), p(-2.3)), ("Refineries", p(-11.0), p(-.7), p(-3.5)),
    ("Banks", p(-9.8), p(-8.7), p(-13.0)), ("Fertilizer", p(-9.9), p(-6.6), p(-14.6)), ("Cement", p(-10.1), p(-10.4), p(-18.2)),
    ("Autos", p(-9.4), p(-7.2), p(-20.0)), ("Textile", p(-10.0), p(-11.1), p(-21.5))], [43, 19, 19, 19], "lrrr")
q.points("Should I sell on Monday?", [
    "Last time most could not: 99 of the 111 shares we track closed locked at the lower limit. Those who held from that close were up 12.5% after 60 sessions.",
    "But July was different: 60 sessions after the ceasefire broke, the index was still 7.4% lower. Borrowed money and money you need soon should not sit in this market."], 25)
q.points("Should I buy refineries because oil is up?", [
    "Not at any price. They fell 11% on day one, then gained 35% in 60 sessions. In November they lost 16% in a month after the government made them carry part of the petrol levy. That deal is reviewed by 7 January."], 25)
q.points("Is this a dip to buy?", [
    "Only with spare money, and in parts. Last time the low came a week later, on 9 March. Across six shocks, parts and one go earned about the same, but parts protect you if day one is not the bottom."], 25)
q.source("PSX prices, our study of June 2025 to December 2026. One war is a small sample, not a promise. General information. We may hold shares in the sectors named here.")
open(O + "card-2.png", "wb").write(q.png("2 of 2", last=True))
