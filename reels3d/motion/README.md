# Motion-graphics reel (brand countdown), built 27 Dec 2026
Toy-style 3D props (three.js) + Roman Urdu captions word by word, drawn frame by frame in a headless browser.
1. Voice: `reels/honda.json` -> voice.yml (Algieba). Word times: faster-whisper -> `cut.py` (shortens silences, 1.10x, adds the held breath
   before the reveal, writes `voice.wav` and `time.json`).
2. Picture: `npm i three@0.170`, fonts from assets/fonts beside index.html, characters exported to host.glb / learner.glb (never committed: designs are locked).
   `node shot.cjs info` (scene times), `node shot.cjs at 1.2,5.6 x out` (stills), `node shot.cjs run K 4 fr` for K 0-3 in parallel (all frames).
3. Sound: `snd.py` (own beat and effects, music 15 dB under the voice), then ffmpeg joins frames and mix.wav.
Next reel: change the script, HD / NUM / segment list in main.js and the props.
