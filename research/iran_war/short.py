"""Small square post: what we expect from PSX on Monday 4 January 2027. Writes out/iran/monday.png."""
import sys
from PIL import Image, ImageDraw
sys.path.insert(0, ".")
from pipeline.notecard import ASSETS, DOWN, GREEN, INK, LINE, MUTED, YELLOW, _font, width, wrap  # noqa: E402
K = 168812.92; S = 2; W = 1080; L, R = 64, 1016
im = Image.new("RGB", (W * S, 1500 * S), "white"); d = ImageDraw.Draw(im)
def t(x, y, s, size, wt=400, c=INK, a="lm"): d.text((x * S, y * S), s, font=_font(size, wt), fill=c, anchor=a)  # noqa: E704
lg = Image.open(ASSETS / "logo-mark.png").convert("RGBA"); h = 84 * S; lg = lg.resize((round(lg.width * h / lg.height), h), Image.LANCZOS); im.paste(lg, (L * S, 52 * S), lg)
x = L + lg.width / S + 22; t(x, 78, "Pakistan Investors", 34, 700); t(x, 116, "@pakistaninvestor", 26, 400, MUTED)
y = 190
def para(s, size=36, wt=400, gap=26):
    global y
    for ln in wrap(s, R - L, size, wt): t(L, y, ln, size, wt); y += size * 1.38
    y += gap - 10
para("PSX on Monday: I now expect the KSE-100 to fall 6% to 9%.", 46, 800, 30)
n = lambda p: f"{round(K * (1 + p / 100), -2):,.0f}"  # noqa: E731
for a, b, c in (("My base case", "-6% to -9%", f"{n(-6)} to {n(-9)}"), ("If Gulf refinery damage is confirmed", "near -10%", "most shares could lock at the lower limit"), ("If ceasefire talks start before the open", "-2% to -4%", f"{n(-2)} to {n(-4)}")):
    d.line((L * S, y * S, R * S, y * S), fill=LINE, width=S); t(L, y + 34, a, 29, 600); t(L, y + 72, c, 27, 400, MUTED); t(R, y + 52, b, 38, 800, GREEN if "bounce" in b else DOWN, "rm"); y += 106
d.line((L * S, y * S, R * S, y * S), fill=LINE, width=S); y += 46
para("Why lower than my 3% to 6% this afternoon: Qatar has shut its gas ports, Iraq's oil loading has stopped and Iran says Hormuz is closed.", 31)
para("Oil: analysts warn Brent could reach $100. It reopens about 4 am on Monday.", 31)
para("Weakest last time: cement, autos, textile. Fastest to recover: oil and gas producers and refineries.", 31)
para("Don't sell good shares in the first hour. Buy only in parts, with spare money.", 31, 700)
y += 4; t(L, y, "Saturday 2 January 2027, 7:45 pm. Last close 168,813.", 23, 400, MUTED); y += 32
t(L, y, "Our estimate, not a promise. General information. We may hold PSX shares.", 23, 400, MUTED); y += 44
d.rectangle((0, 0, W * S, 12 * S), fill=GREEN); d.rectangle((0, 12 * S, W * S, 17 * S), fill=YELLOW)
im.crop((0, 0, W * S, round(y * S))).resize((W, round(y)), Image.LANCZOS).save("out/iran/monday.png"); print(W, round(y))
