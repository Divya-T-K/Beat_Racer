# Beat Racer

A neon rhythm racing game built with HTML5 Canvas and vanilla JavaScript.
Speed up by tapping on the beat, drift through marked corners on the beat,
and chain hits into combos. Everything — graphics and audio — is generated in
code inside one self-contained `index.html`. No libraries, images or sound files.

## Play

1. Open `index.html` in Chrome or Edge (double-click it, or drag it into a browser window).
2. Click or press a key once so the browser allows sound.
3. Choose **START GAME**, pick a level, and race.

No server, build step or internet connection is needed.

## Levels

| | Level 1 — Rhythm Road | Level 2 — Neon Switch Circuit |
|---|---|---|
| Tempo | 100 BPM | 120 BPM |
| Timer | 120 s | 100 s |
| Track | 1000 units | 1500 units |
| Top speed | 180 km/h | 200 km/h |
| Collision limit | 3 hits (4th loses) | 2 hits (3rd loses) |
| Timing windows | ±120 ms PERFECT · ±240 ms GOOD | ±80 ms PERFECT · ±160 ms GOOD |
| Special | 6-step tutorial, 3 checkpoints with clean-run bonus | 100 energy (tap −2, drift −5, throttle −2/s, PERFECT refunds), 3 beat switches that open 3 gates, alternating tap/drift pattern zones |

## Controls

| Action | Keyboard | Mouse / touch |
|---|---|---|
| Accelerate (hold); beat boost (tap on the beat) | W or ↑ | Left click / tap for a beat boost |
| Steer | A / D or ← / → | Move the pointer |
| Drift (hold, steer into the corner) | Space | Hold right button |
| Brake | S or ↓ | — |
| Pause / resume | P or Esc | II button |
| Restart | R | ↻ RESTART button |
| Sound on / off | N | ♪ button |
| Menus | Enter, ← / →, Esc · 1 / 2 jump to a level · L level select | Click buttons and level cards |

## Scoring

- PERFECT tap +100 · GOOD tap +50 · PERFECT drift +150 · GOOD drift +75 · MISS 0
- Combo multiplier: ×1.5 at 10, ×2 at 20, ×3 at 35, ×4 at 50
- Repeated misses, crashes and wall hits break the combo
- Bonuses: clean checkpoints (Level 1), on-beat switches (Level 2), finish bonus for time and hits left
- Best score per level is saved in your browser

## Folder contents

```
beat-racer/
├── index.html      The game (final build) — this is all you need to play
├── README.md       This file
├── phases/         Snapshots of each development phase, each playable on its own
│   ├── phase1-racing-scene.html
│   ├── phase2-rhythm-mechanics.html
│   ├── phase3-level1-rhythm-road.html
│   ├── phase4-level2-neon-switch-circuit.html
│   └── phase5-polish.html
└── tests/          Automated browser tests (optional, for development)
    ├── final_suite.py     96-check suite covering the whole test checklist
    ├── level2_bots.py     Careful vs wasteful bot runs through Level 2 (energy balance)
    └── perf_compare.py    Per-frame cost of the Phase 5 build vs the final build
```

## Running the tests (optional)

Requires Python 3.9+ and Playwright:

```bash
pip install playwright
python -m playwright install chromium

python tests/final_suite.py                       # everything (~10 minutes)
python tests/final_suite.py startup controls      # or pick sections
python tests/level2_bots.py all                   # careful bot wins, wasteful bot runs out of energy
python tests/perf_compare.py
```

Sections: `startup controls rhythm scoring level1 level2 states polish stress perf`.
Screenshots are written to `tests/screenshots/`. The tests drive the game through a small
debug handle the game exposes as `window.__beatRacer`.

## Tuning

All rules live in the `CFG` defaults and the `LEVELS` table near the top of the script in
`index.html` (tempo, timers, timing windows, speeds, energy costs, track layouts).
`INPUT_OFFSET` (seconds) shifts the timing windows if your setup registers taps late,
for example with Bluetooth headphones.

## Known limitations

- On a portrait phone screen the game is small; landscape or a desktop window works best.
  Touch supports steering and beat taps only (no on-screen drift or brake button).
- No in-game latency calibration screen (use `INPUT_OFFSET` in the code).
- Best scores live in this browser's local storage; private windows or cleared site data reset them.
- Audio is simple synthesized tones rather than composed music.
- Tested in Chromium (Chrome / Edge engine); not tested in Firefox or Safari.
