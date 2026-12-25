# Instagram: @pakistaninvestor

## Post tracker
| # | Posted | Type | Post | Views | Reach | Likes | Comments | Sends | Saves | Follows | Avg watch | Lesson |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Night of 25-26 Dec 2026, about midnight PKT | Reel, 45 s | Paisa wapas kab chahiye? | | | | | | | | | |
| 2 | planned Mon 28 Dec, 9 pm | Reel, 39 s | Filer ya non-filer? | | | | | | | | | |
| 3 | planned Wed 30 Dec, 9 pm | Swipe, 6 slides | 1 saal ya 5 saal? | | | | | | | | | |
| 4 | planned Fri 1 Jan | Reel | PSX in 2026 (after the 31 Dec close) | | | | | | | | | |

Compare posts on sends per 1,000 reached and on average watch time. Review every Sunday; after 12 posts make more
of the best type and drop the weakest.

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
