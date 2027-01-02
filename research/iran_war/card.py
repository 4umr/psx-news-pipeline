"""Two-page explainer: the strikes of 2 January 2027 and what PSX did in the 2026 war. Figures from study*.out. Writes out/iran/."""
import os
import sys
import yaml
sys.path.insert(0, ".")
from pipeline.notecard import Note  # noqa: E402
cfg = yaml.safe_load(open("config.yaml")); O = "out/iran/"; os.makedirs(O, exist_ok=True)
D = "Saturday 2 January 2027, 2:30 pm"; K = "Iran strikes explained"
p = lambda v: (f"{v:+.1f}%", v)  # noqa: E731
q = Note(cfg, K, D); q.h1("US and Israel have attacked Iran again. What is confirmed so far")
q.para("The strikes began after midnight on Saturday, Iran time. Israel and US Central Command have both confirmed them, and US officials expect several days of fighting.", 27)
q.points("Confirmed or officially stated", [
    "Israel says hundreds of military targets were hit and a fourth wave is under way. The UN nuclear agency confirms Fordow was attacked, with no rise in radiation reported outside the site.",
    "Iran fired missiles at Israel and the Gulf. In Dubai, falling debris killed one person and injured 12, Pakistanis among them.",
    "Iran has ordered tankers not to dock at terminals in the Gulf and Gulf of Oman from 6:30 pm today, Pakistan time."], 26)
q.points("Not confirmed. Please do not forward as fact", [
    "That Supreme Leader Mojtaba Khamenei is dead. Israel says he was hit and the result is being assessed. Trump put it at \"50-50, maybe 70-30\".",
    "That a Gulf oil facility has been hit. No verified case so far.",
    "The final death toll. Iranian media now say at least 49."], 26)
q.exhibit("Dates to watch", "Pakistan time")
q.table(["When", "What"], [
    ("Today, 6:30 pm", "Iran's tanker ban starts: do ships keep loading?"),
    ("Today, 7:00 pm", "Trump's press conference"),
    ("Sunday 3 January", "New US Congress sits, wants a vote to end the war"),
    ("Monday, about 4 am", "Oil trading reopens. Brent last closed at $90.33"),
    ("Monday morning", "PSX opens. KSE-100 last closed at 168,813"),
    ("Thursday 7 January", "Petrol levy deal with refineries ends"),
    ("Monday 25 January", "State Bank interest rate decision")], [33, 67], "ll")
q.source("CNN, NBC, Al Jazeera, Newsquawk, Arab News, Clash Report (Brent). This is a moving story: check the time on this card.")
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
