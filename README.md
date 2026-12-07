# fairy

A personal AI fairy companion, inspired by Pixel Chix, that lives on a Raspberry Pi 4
(moonstone, a Corvis fleet node) behind a Waveshare 10.4HP-CAPQLED touchscreen: 1600x720
pixels, 20:9, landscape, a QLED (backlit LCD) panel with capacitive touch over USB.

## What it is made of

- **Art direction**: a stop-motion fairy in a richly painted woodland home, with
  layered 2D scenery: background, midground and foreground. Warm lamplight, deep
  plum shadows and the storybook character identity remain. The scenery references
  Lantern Dock’s artwork and Copying Dusk’s separate collage layers. Every image is
  painted larger than its display size and only ever reduced. The original room uses Gemini;
  the painted character and furnished room use Codex's built-in image tool. Prompts and
  generator provenance are kept with the assets.
- **App**: TypeScript and PixiJS, full screen on the Pi, served from the Pi itself.
- **Planned mind**: Goals, Planner, a hierarchical state machine (HFSM), Reflexes and Execution.
  A cloud language model may only propose actions from the fairy's typed action list; the
  state machine validates every one before it runs, and everything but conversation
  is intended to work offline. The complete companion behavior is not implemented yet.

## Current direction and implementation

The operator confirmed this direction on 2026-12-03: the fairy character is stop-motion;
2D layering is for the scenery. The final character animation is still in progress.
The existing painted-frame experiments do not establish a finished stop-motion pipeline,
and no physical-puppet process or new authoring tool is selected by this clarification.
See [the plan](docs/PLAN.md) and [art bible](docs/ART_BIBLE.md) for the current requirements.

The interactive storybook study at `storybook.html` has a seated painted figure with
head/eye sequences over a scenery film. Route C's landed yawn key and manifest are retained;
later experimental takes reported on the board are not a completed animation in `main`.
See [Route C](docs/animation-research/route-c.md) for the measured boundary.

The [bear in the clearing](https://moonstone.tailc6ff2a.ts.net/bear.html) at `bear.html` is
the first page built to the 2026-12-06 direction: a stuffed bear rendered in Blender as
stop-motion pictures, twelve a second, standing in layered 2D scenery laid out at the
1600x720 stage. Tap him and he waves; tap anywhere else and he walks until he stands under
the tap, in front of the rock and the mushroom and behind the grasses; left alone he
breathes and now and then looks round. The scenery sways and dust drifts on every display
frame while he changes only with his next picture. It is one bear, one clearing and three
actions: no outfit, no sitting or sleeping, and none of the planned mind. Sources and
hashes of the plate and his 84 pictures are in `app/static/bear/provenance.json`.
The page's poster is its own first picture, so he is there from the first paint. He wakes
once the scenery and his breathing have arrived, under 4 MB, and his other actions follow
in the order wave, walk right, walk left, look; a tap for one still on its way is kept and
played when it arrives. A bar shows how much of his art is here, and a picture that cannot
be loaded is named on the page.
The page also tells the place it was served from what happened: one JSON record by
`sendBeacon` to `/api/client-log` when it opens, when its poster is up, when he wakes, when
all his art is here, when it is left, and for every error it shows or throws, each with
the milliseconds since it opened, how many of his 88 pictures had arrived, the window's
size and pixel ratio and the connection the browser reports (`app/src/bear/report.ts`,
`app/src/bear/page.ts`). Nothing on moonstone keeps those records yet: its `tailscale
serve` answers that path with no handler, and the sink is the open half of board task
`29532821`.

## Retained earlier prototypes

The PixiJS renderer, responsive stage, wing flutter, hover, eye-only blink, tap-to-fly and
touch wave are implemented, with changing lamplight and drifting window fireflies.
A painted character and furnished twilight room replace the geometric
prototype; visual verification is tracked in board task `faf7facb`. Autonomous behavior,
memory, voice and conversation remain planned. See `docs/PLAN.md` for the current scope
and `docs/ART_BIBLE.md` for art direction. The original page remains a 2D puppet;
it is a retained prototype, not the current character target.

A separate [character study](https://moonstone.tailc6ff2a.ts.net/trial.html) uses a real
65-bone 3D rig with painted textures. Tap the floor to walk, tap her for a reaction,
and use the outfit button to switch between two fitted garments while animations
continue. The room has a changing lamp glow, drifting motes and swaying foreground
foliage. This is an earlier rigged-character experiment; the source model's face, proportions
and clothes are not Rose's final design. Its unfinished rig and wardrobe work is not a
prerequisite for the selected stop-motion direction. Asset sources,
licenses and derivations are in `assets/character/rose3d/README.md`.

Work is tracked in board room `fairy`.

The single development checkout is `/home/corvis/PROJECTS/fairy`, on `main`.
See [repository state and cleanup evidence](docs/REPOSITORY.md).
