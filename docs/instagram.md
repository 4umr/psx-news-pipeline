# Instagram: @pakistaninvestor

## Post tracker
| # | Posted | Type | Post | Views | Reach | Likes | Comments | Sends | Saves | Follows | Avg watch | Lesson |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Night of 25-26 Dec 2026 | Reel, 45 s | Paisa kahan lagaun? (wapas kab chahiye) | 256 | | | | | | | | |
| 2 | by 2 Jan 2027 | Swipe | 10 saal pehle 1 lakh kahan lagate? | 155 | | | | | | | | |
| 3 | by 2 Jan 2027 | Reel, 68 s | Watchlist 2027 (APL +74% cover) | 496 | | | | | | | | |
| 4 | by 2 Jan 2027 | Reel, 2 min 56 s | T-bills, start to finish (three friends) | 3,689 | | | | | | | | Best so far |
| 5 | by 2 Jan 2027 | Reel, 50 s | Kitne shares rakhne chahiye? | 1,528 | | | | | | | | Title cut off in the grid |
| next | Sat 2 Jan, 9 pm | Reel, 21 s + 3 stories | FinVision at CUST |  | | | | | | | | |
| next | Sun 3 Jan, 9 pm | 4 slides | FinVision at CUST |  | | | | | | | | |
| next | Mon 4 Jan, 9 pm | Reel, 39 s | Filer ya non-filer? |  | | | | | | | | |
| next | Wed 6 Jan, 9 pm | Swipe, 6 slides | PSX in 2026 |  | | | | | | | | |
| next | Fri 8 Jan, 9 pm | Reel, 43 s | Sona, shares ya T-bills? |  | | | | | | | | |
| hold | script waiting for the owner | Reel, 63 s | Pakki tip? |  | | | | | | | | |

Views read from his profile on 2 Jan 2027, 2:51 pm: 117 followers, 5 posts, 7.1K views in 30 days, highlight "Join here". The exact posting dates are not known, so
views are not yet comparable. **Covers: the profile grid cuts 240 px from the top and bottom of a 1080x1920 cover. Keep the title below y=300 and above y=1620.**

Compare posts on sends per 1,000 reached and on average watch time. Review every Sunday; after 12 posts make more
of the best type and drop the weakest.

## Reel style from 29 Dec 2026 (owner's choice; use it for every new reel)
- **Like reel 1: friends talking to each other in the 3D studio.** Each has an own voice; the camera cuts between close-ups and
  two-shots; Roman Urdu captions; a bold question in the first second; big numbers above their heads.
- **The characters must carry the story.** Each holds or does something that shows the point (gold bar that grows and shrinks, PSX
  board that turns red, T-bill paper) and the others react. If the reel works without them, the script is wrong.
- Rejected by the owner (29 Dec): three figures standing in a row under a chart on a white page ("looking like a cartoon").
- Abdullah (yellow hoodie), Umer (black jacket) and the girl (navy, no name yet) are the signature. Models are never committed.
- Source of reel 5: script `reels/team.json`; scenes, props and acting inside `job.enc` (whole scenes at 15 frames a second);
  a full 1080x1920 frame takes about a minute on a GitHub machine, so 650 frames need 40+ minutes on 16: draw at 75% size, or put
  the missing frame numbers in `todo.json` and run again; always check that no frame is missing before sending.
  `engine/reel5.py` = edit, `engine/sound5.py` = sound. The rejected white version is in `motion/whowon/`.
- Reel 5 numbers (Rs 1 lakh to 24 Dec 2026, before tax, `research/best_days/reel_numbers.out`): 10 years gold 7.7 lakh, PSX 3.6,
  T-bills 3.2; 5 years PSX 3.8, gold 3.2, T-bills 2.1; 1 year T-bills 1.12, PSX 98,000, gold 82,000. Gold uses the local 24k tola
  rate, not the world price. One-year periods since 2010: PSX down 25%, gold down 24% of the time.
- Reel 6 (T-bills, `reels/tbills.json`, `reels3d/engine/reel6.py`, `sound6.py`): SBP cut-off rates of 23 Dec 2026 (12.25 / 12.47 / 12.69 / 12.90%),
  Rs 1 lakh in 12 months costs Rs 88,602; Rs 1.154 trillion raised; CPI 9.7% (Nov 2026); 19 of 19, 4 of 12 and 9.8 / 17.1 lakh from
  `docs/market-compass.md` and `research/market_compass/together.out`. Left out because sources disagree: the exact tax rate, and whether
  small bids get the cut-off or the average rate. New opening (`reel6b.py`, `sound6b.py`, `reels/tbills-hook.json`): the owner wants a
  serious hook with the topic on screen from the first second, no joke. Rs 1 lakh for a year in T-bills = 1.117 before tax. The rates and "6 January" date: re-record or re-caption before posting it later.

- Reel 8 (`reels/how-many.json`, `reel8.py`, `sound8.py`): owner sent another page's reel on the topic; only the topic was used, the test is our own (`research/how_many`). Story in one order, one idea a scene,
  one picture for the reason (one rope = one sector). That order is the lesson from reel 7, which jumped in time and hid its point.
- Reel 7 (Pakki tip, `reels/pakki-tip.json`, `reel7.py`, `sound7.py`): owner sent a talking-head reel about tips and wanted it shorter, in our style. New idea that
  works: the chart is the stage; Abdullah stands on a platform that follows the real closing prices. Closes checked in two sources (36.70 on 8 Oct,
  302.46 on 13 Nov, 48.88 on 18 Dec 2026; 16 falling sessions; 1,571 shares on 17 Nov). The share is not named. 18 of 21 = Arif Habib research, credited.
  Our own test (`research/pakki_tip/after_jump.out`): of 1,076 shares that doubled in 60 sessions, 37% were lower a year later (any share 36%), but a
  buyer was down 40% at some point in 35% of cases (any share 20%). So never say "every tip loses"; say the late buyer cannot get out.

## January plan with the community's ideas (proposed 26 Dec 2026, waiting for the owner's OK)
Members asked for: global news and PSX, stock analysis, owning the brands they use, how much the market grows, and the
dark side (crashes, flat years). Fitted into the existing three series:
| Date | Series | Post | Checked facts (KSE-100 closes to 24 Dec 2026, the index includes dividends) |
|---|---|---|---|
| Fri 1 Jan | Pakki tip? | PSX in 2026 | final number after the 31 Dec close |
| Mon 4 Jan | Yaar, sawal hai! | Honda chalate ho, ya Honda ke malik ho? | 24 Dec: HCAR 188, ABOT 1,030, NESTLE 7,115 |
| Wed 6 Jan | Number bolte hain | 18 saal, kitne green kitne red? (growth) | 2008-2025: 13 up, 5 down; Rs 1 lac Dec 2007 = Rs 11.3 lac |
| Fri 8 Jan | Kitne shares? | 1, 5 ya 20 shares? | research/how_many |
| Mon 11 Jan | Yaar, sawal hai! | Market crash ho jaye to? (dark side) | 2008: -69%, 4.5 years to a new high; 2017: -49%, 6.4 years |
| Wed 13 Jan | Number bolte hain | Company ka X-ray (first stock analysis) | profit, debt, dividend, risk; no call, no target |
| Fri 15 Jan | Pakki tip? | Tel mehnga = PSX down? (global news) | after oil +15%: index +5.3% in 60 sessions, any day +4.2% |
| Mon 18 Jan | Yaar, sawal hai! | Rs 10,000 se kaise shuru karein? | |
| Wed 20 Jan | Number bolte hain | Fake broker ki nishaniyan | |
| Fri 22 Jan | Pakki tip? | Interest rate aur aap ke shares (SBP 25 Jan) | event_stats.json |
Moved to late January: filer list check, buying before a dividend, gold or shares. P/E goes inside the X-ray post.
Rule for news and geopolitics: only "what it did to PSX before", with numbers; no politics, no sides, no prediction.

## Style (decided by the owner)
- Voice in Urdu; every word on screen and in captions in ROMAN URDU (Inter Bold). Urdu script looked odd to him.
- Natural spoken lines, large text, quiet sound effects, no AI-looking visuals. Tagline: Sawal aap ke, research hamari.
- Characters: Abdullah (yellow hoodie, glasses) asks; Umer (black jacket, beard) explains with numbers; the girl
  (no name yet) raises the risk. The first chunky style is final, not the taller one.
- No buy or sell calls, no price targets. "Sirf maloomat ke liye, investment advice nahi."
- Realistic AI voice: turn on Instagram's "Made with AI" label. Still slides of the cartoons need none.
- Rhythm: Monday reel (beginner question), Wednesday swipe, Friday reel (a common belief tested), 9 pm.

## How a reel is made (`reels3d/`)
1. Script in `reels/NAME.json` (a = Abdullah/Fenrir, h = Umer/Algieba, g = girl/Sulafat); a push records the voices
   (voice.yml, run artifact "voice"). `engine/words.py` checks every word and its time.
2. `engine/mixv2.py` cuts the takes into a conversation (`time.json`, `voice.wav`).
3. `engine/clips.py` holds the acting per line. `lock.sh job DIR` (clips.py, time.json, voice16.wav) and a push draws the
   frames on 16 GitHub machines in about 5 minutes (reel-render.yml); `engine/fetch.sh RUN DEST KEY` unlocks them.
4. `engine/reel2.py` = edit and captions (`reel1.py` has the shared helpers, `roman.py` the Roman lines, `txt.py` the
   lettering), `sound2.py` = music and effects, then ffmpeg joins the parts. `swipe2.py` = slides, `story.py` = stories.
- Character designs are only in `designs.enc` (opens with the repository secret). Never commit them, their frames or
  anyone's photos in the clear. Paths in the engine files point to the session's scratch folder: adjust them.

## To improve next
- The owner's own voice for Umer; reuse saved idle movements; more expressions (`portrait.py` adds a real smile);
  shorter reels (25 to 30 s); a name for the girl.

## Format: brand countdown (27 Dec 2026, `reels3d/motion/`)
- From a reference reel Umer liked (rank countdown with 3D objects). Taken: the structure (question, mystery boxes, countdown, twist, lesson, comment
  question), one object per scene, word-by-word captions, progress bar. Not taken: its design, logo, stock-pick angle or 165-second length.
- Reel "Honda vs Honda" (51 s): Rs 1 lakh in five household names, 23 Dec 2016 to 24 Dec 2026, dividends reinvested, before tax: Bata 29k, Honda Atlas
  Cars 41k, Nestle about 1.2 lakh, Abbott about 1.5 lakh, Atlas Honda about 6 lakh (system 5.7, by hand 6.1); KSE-100 3.6 lakh. EPS FY17 to FY26:
  HCAR 43.0 to 22.6, ATLH 36.3 to 170.2. Checked two ways. Colgate left out: its 2018 bonus does not show cleanly in the price data.
- No buy or sell advice, no company logos (generic props). Status: made, not posted yet.
- Version 2 (same day, "texts and everything better"): captions of 3 to 5 words with the spoken word in gold (no faded words), digits instead of number
  words, result line under each number (71% nuqsan), all text above Instagram's bottom buttons, brighter gold, car and bike on a moving road, milk
  poured into the glass, camera push on every reveal. Keep these for the next reel.

## Reel "2027 ki watchlist" (27 Dec 2026, `reels3d/motion/watch2027/`)
- Umer: the brands reel was not like the one he sent. What he likes: white research card with ticker, price and P/E, REAL report lines with a highlighter,
  a different 3D object per company, a 2027 question. Ours: deep green around a white card, gold accents, one risk ("Khatra") per company, no buy words.
- Companies are ranked by an objective number, not opinion: cash dividend of the last 12 months / price on 24 Dec 2026: POL 14.2% (Rs 100), INDU 11.1%
  (Rs 200), APL 10.6% (Rs 60), HUBC 9.6% (Rs 20), EFERT 5.9% (Rs 13.25). P/E on the last 4 quarters: 5.7, 5.4, 3.5, 5.3, 12.2.
- Report lines (quarter to 30 Sep 2026): POL profit 5,429 to 8,192 mn; APL 3,811 to 6,639 mn; INDU 9,976 to 13,380 units, used imports 1,132 to 5,897
  (against the quarter before); HUBC car plant "by the end of the current calendar year" (no news by 27 Dec that production started); EFERT urea market share 32% to 38%.
- Prices are dated on screen: post within a few days or update the card. Clips are cut from the PDFs (pdftoppm), not committed.
- Umer (27 Dec): no "Sirf maloomat ke liye / Investment advice nahi / Hum malik ho sakte hain" lines in the video; every reel ends with "Link in bio" (spoken + on
  screen) for the WhatsApp community. Price date and source line stay.

- Urdu v2 (29 Dec): Indus Motor's risk scene also shows the possible customs claim of about Rs 73 billion (2026 annual report, no provision). Post this file, not the
  earlier Urdu one. The English version still lacks it.

## Accuracy check before every research post (Umer, 27 Dec 2026: "we are researchers, accurate at everything")
The first cut of the 2027 reel had only true numbers and still misled in four places. Before anything is sent to him:
1. One quarter is labelled as one quarter, and the year so far is checked too (EFERT urea share 38% in Jul-Sep, but 28% over 9 months against 30%).
2. P/E on unusual quarters gets a note with the P/E on normal profit (APL 3.5, about 6 on its earlier 8 quarters).
3. Say WHY profit rose: price or volume (POL +51%: crude sold 31% dearer while crude production fell 9%).
4. Every comparison names its base (used imports against the quarter before, not a year ago).
5. How the companies were chosen is said openly, with checks they fail (HUBC passes 2 of our 6 and trades under its 200-day average).

- English version of the 2027 reel (27 Dec): own English voice (Algieba, `reels/watch2027en.json`), all screens in English, files in `watch2027/en/`. Growth labels now
  say "vs last year" in both languages. Do not post both languages on the page in the same week.
- English voice (Umer: the first one "looks so bad"): no <short pause> tags, connected sentences with contractions, style without an accent request, no speed-up, pauses
  only shortened above 0.4 s, music 16 dB under the voice. Voice Charon (Algieba is for Urdu). Avoid "isn't" for key facts: three of four voices made it sound like "is in".

- Returns table post, 2026 (27 Dec, `reels3d/motion/returns2026/`): nine assets against inflation. Property stands apart from the ranking (Umer doubted the broker figure, rightly): Zameen.com homes, asking prices, one year: Islamabad +3%, Lahore +7%, Karachi +15%; plots 15-28%. Never rank property beside traded prices. PIBs left
  out: 12.1% at one broker, 6% (3-year) at another. Own calculation to 24 Dec: S&P 500 with dividends +8.2% in rupees, dollar -1.4%, KSE-100 -3.9%, gold -17.1%, silver -39.8%.

- Own voices (27 Dec): test passed on this machine, free. Gemini reads the Urdu, Chatterbox voice conversion (MIT licence) changes it into the speaker's voice, about 1.5 s of work
  per second. Likeness 0.90 where the same person scores 0.95; a few consonants get softer, so check every line. Recordings and voice files are NEVER committed. Each person
  records their own consent line. Paid step up: ElevenLabs Creator (professional clone, Urdu in v3 / v4). OmniVoice reads Urdu but its model is non-commercial.
