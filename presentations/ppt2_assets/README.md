# ppt2_assets: design system and engine for `ppt2.html`

AirMouse Progress Review 2 deck (Team AeroXMD, N2621827). This deck is plain HTML, CSS and
JavaScript. It needs no build step, no server, no network and no third-party library.

## Opening the deck

- Open `presentations/ppt2.html` in Chrome, Edge or Firefox. A double-click works because the
  deck runs from `file://`.
- The stage is a fixed 1920 × 1080 canvas, scaled to fit the window. Press **F** for fullscreen.
- Deep links:
  - `ppt2.html#6` opens slide 6.
  - `ppt2.html#6.3` opens slide 6 at click 3.
  - The address bar follows the deck as you move, so a reload keeps your place.
- Static view: `ppt2.html?static` renders every slide at its final build with no motion. Use it to
  print to PDF (landscape, margins none, background graphics on) or to check content.

## Keys

| Key | Action |
| --- | --- |
| → ↓ Space PgDn Enter, click | Next build, then next slide |
| ← ↑ PgUp Backspace, click on the left quarter | Previous build (exact reverse, applied instantly) |
| Home / End | First slide / last slide at its final build |
| digits, then Enter | Go to that slide |
| O | Overview grid (click a thumbnail; Esc closes) |
| N | Speaker notes panel, with step counter, next-slide title and elapsed time |
| Z | Switch the zoom tour on slide 6 on or off |
| I | Show the hidden slides: the backup wiring diagram and the team checklist (never printed) |
| F | Fullscreen |
| H or ? | Help overlay |

On touch screens, swipe left or right. Moving the mouse to the bottom of the screen shows the
control bar.

Rapid key presses are safe. Each press finishes the running transition first, so the state
always matches the slide and build shown.

## Motion

Build state is a pure function of the slide and the click number. Going back re-applies the
earlier state with transitions off, so reverse is exact.

| Transition | Behaviour |
| --- | --- |
| Slide to slide, forward | The camera flies over a top-down maze plan. A drone with a LiDAR sweep follows a corridor route between the two slide "pads", then the next slide lands. About 1.5 s. |
| Slide to slide, backward | Instant. |
| Slides marked `data-continue` | Cross-fade instead of a flight, for visual carries between neighbouring slides. |
| Within a slide | Reveals (fade / rise / wipe / scale / pop / blur), SVG paths drawing on, highlight sweeps, count-ups and data packets moving along diagram edges. |
| Zoom tour (`data-cam`) | The camera frames one zone per click with a viewfinder, then returns to the whole figure. |

Reduced motion follows the operating system's *reduce motion* setting:

- flights are replaced by cuts;
- moving packets and looping animations are hidden;
- reveals shorten to 0.2 s and zoom-tour camera moves to 0.3 s.

The `?static` view has no motion at all, and the zoom tour is off.

## Authoring a slide

```html
<section class="slide s-mine" data-title="Short title" data-section="Chrome label">
  <div class="hd">
    <div class="eyebrow">07 · Section</div>
    <h2 class="title">Headline as a full sentence</h2>
  </div>
  <div class="rv up" data-step="1">Appears on click 1</div>
  <div class="takeaway">
    <p data-only="0">Caption on entry</p>
    <p data-only="1">Caption after click 1</p>
  </div>
  <aside class="notes">Speaker notes (press N).</aside>
</section>
```

### Builds

- `data-step="k"`: the element appears at click k (0 = on entry).
- Descendants with `rv`, `draw`, `hl`, `bar-fill`, `count` or `pk` follow their nearest
  `data-step`.
- `data-only="k"`: the element is shown only at click k. Use it for captions or for stickers that
  replace each other.
- `--d: 300ms` (inline style): delays one reveal within its click.

### Reveal classes

- `rv` plus one of `fade`, `left`, `right`, `up-lg`, `down`, `scale`, `pop`, `blur`, `wipe`.
- `draw`: SVG stroke draw-on. Needs `pathLength="1"`; dashed strokes fade instead.
- `hl`: highlighter sweep behind text.

### Status tags

Write `<span class="st sim">Sim-tested</span>`. The variants are:

| Class | Status |
| --- | --- |
| `val` | Validated |
| `sim` | Sim-tested |
| `impl` | Implemented |
| `dev` | In development |
| `des` | Designed |
| `prop` | Proposed |
| `tbd` | TBD |
| `conf` | Confirm |

A plain `<span class="tag">SIM-TESTED</span>` is classified automatically.

### Slide attributes

- **Zoom tour.** Put `data-cam=".zone-a | .zone-b | all"` on the slide. Each entry is a selector
  for one click after the last `data-step`. Mark the zones with `class="camzone"`.
- **Exact caption count.** Add `data-cap-exact` when the zoom tour has its own captions. Only
  `data-step` then counts towards the build total in the static view and the overview.
- **No chrome.** `data-bare` hides the slide counter and brand (used on the cover).
- **Internal slide.** Add `class="internal"`. Such slides sit after the last main slide, are
  skipped unless I is pressed, and are never printed. Delete the internal slide before
  submission.
  Add `backup` too (`class="internal backup"`) for a slide that is fine to show, such as the detailed
  wiring: it stays hidden behind I but is kept in the shared file, and its footer reads BACKUP.
- **Hide from a click on.** `data-until="k"` on a `.rv` element shows it until click k, then hides it
  (slide 7 uses it to flip each Review 1 card and to swap the title).

### Generated figures

Figures are built from data in `js/figures.js`, using the components in `js/components/`:

| Component | What it draws |
| --- | --- |
| `uav.js` | Top-down quadcopter |
| `maze.js` | Maze frame, walls, rooms, LiDAR ray-cast |
| `diagram.js` | Zones, nodes, edges with labels and packets, tag boxes |

Each figure fills an empty `<svg id="…">` in the slide. Edit the node and edge lists there, not
the SVG output.

## Files

```
ppt2_assets/
  css/
    fonts.css        @font-face rules (bundled, offline)
    tokens.css       palette, type stacks, easing, timings
    base.css         stage, slide, type scale, reveal classes, takeaway captions
    components.css   cards, pills, status tags, diagram, maze, UAV, tables
    slides.css       per-slide layout (.s-cover, .s-mission, .s-base, .s-arch, .s-legacy)
    chrome.css       counter, progress bar, brand, control bar, overview, help, notes panel
    animations.css   keyframes, camera zoom, flight transition, static / reduced-motion / print
  js/                classic scripts sharing window.AX, loaded in this order:
    core.js          flags (?static, reduced motion), seeded RNG, path helpers, status classifier
    data/mazes.js    simulation maze geometry (generated, see below)
    components/      uav.js, maze.js, diagram.js
    figures.js       builds the SVG figures of each slide
    camera.js        zoom-tour framing
    flight.js        slide-to-slide maze flyover
    panels.js        overview, help, notes, toast
    deck.js          engine: builds, navigation, keys, deep links, scaling
  fonts/             woff2 files (licences below)
  img/               slot for real screenshots or photos (empty)
  tools/
    export_mazes.py  regenerates js/data/mazes.js from our maze generator
```

The scripts are classic `<script>` files, not ES modules, so that the deck works from `file://`.

## Maze data

`js/data/mazes.js` is generated from `src/quadcopter_bringup/quadcopter_bringup/maze_world.py`
with the same arguments as the easy, medium and hard levels of `x500_px4_gazebo.launch.py`
(seed 3). The maze figures and the flight backdrop are therefore drawn from the team's own
simulation worlds.

If the generator or the levels change, regenerate the data:

```
python3 presentations/ppt2_assets/tools/export_mazes.py
```

## Images

Only real captures go in `img/`. Everything else in the deck is drawn as a schematic (maze, LiDAR,
architecture); there are no fabricated screenshots or stock images.

`img/gcs_full_*.png` are five unretouched RViz window captures from one complete SITL run on
22 Dec 2026, used on the "Ground station, live" slide (deck position 14):

- Command: `x500_px4_gazebo.launch.py difficulty:=hard maze_seed:=3 headless:=true`; START was the only command sent.
- Outcome: DONE at 22:43 of flight (RETURN at 21:52, "search complete, 98 % seen"); 6 of 6 survivors,
  all in their true grid box; a wrong box (I13) was listed from 17:19 until about 19:16.
- `img/gcs_full_run_status.log` has the mission status recorded about every 22 s (67 frames).
- `img/rv3_*.png` are unretouched crops of the same run, used on the localisation, perception,
  exploration, survivors, mission and safety slides.
- `img/gcs_sitl_*.png`, `rv_*.png` and `gcs_sitl_run_status.log` are from the first, partial run
  (stopped at 8:16). The deck no longer uses them; they are kept as a record.
- `presentations/ppt2_content_audit.md`, section 4, records both runs in full.

Slide 5 shows two team CAD renders of the custom frame, `img/custom_frame_1.jpg` (isometric) and
`img/custom_frame_2.jpg` (top view). They are design images, not photos of a built frame. To swap in
photos later, replace these files (same names) or point the two `<img>` tags at new ones; if a file
is missing, its box falls back to a dashed placeholder.

`img/gz_*.png` are Gazebo views of the same maze, rendered from straight above, from a second run
with the Gazebo window open. `img/rv_*.png` are crops of the first run's RViz window. The audit lists
the details.

`img/nidar_logo.png` is the NIDAR logo from the official rulebook (NIDAR-26-27-Rulebook-Ver_2_2.pdf,
page 3), recoloured to match the green mark on the rulebook cover and given a transparent background
for the light slides. It appears on the cover and, through `css/chrome.css`, in every slide header.

`img/iit_mandi_logo.png` is the IIT Mandi logo, rasterised from the vector `iit_mandi_logo.pdf` in the
team's gps-denied-vtol report; it sits beside the NIDAR logo on the cover.

`video/hw_demo_outdoor.mp4` is a 720p re-encode of the team's outdoor flight video
(youtube.com/watch?v=y1GYuHiDs4U); `img/hw_demo_poster.jpg` is its frame at 11 s. The deck plays it on
the "Hardware flight demo" slide; the share build embeds both, so the shared file plays offline.

To add another capture:

1. Put the file in `img/`.
2. Reference it as `<img src="ppt2_assets/img/…">`.
3. Caption it with its source and date.

## Sharing one file

`ppt2.html` needs the `ppt2_assets/` folder beside it. To send the deck as a single file, run:

```
python3 presentations/ppt2_assets/tools/build_single.py
```

This writes `presentations/AeroXMD_N2621827_AirMouse_Review2.html` (about 1.4 MB), with every
stylesheet, script, font and image inlined; it opens offline on its own.

The shared copy leaves out the team checklist, the speaker notes and the HTML comments; it keeps
the backup wiring slide (class `internal backup`), still hidden behind I. Use
`--keep-notes` or `--keep-internal` to include them.

Rebuild it after every edit to `ppt2.html` or `ppt2_assets/`; the shared file is generated, so do
not edit it by hand. The script lists any placeholders still empty and any CONFIRM tags still
visible.

## Font licences

The fonts are bundled and loaded offline:

- **Bricolage Grotesque** (display), **Instrument Sans** (body) and **JetBrains Mono** (labels):
  SIL Open Font License 1.1.
- **AX Symbols:** a glyph subset of Noto Sans Mono (SIL Open Font License 1.1). It supplies the
  arrows and maths signs (→ ↔ ≤ ≥ × √ σ θ …) that the Latin subsets lack.
