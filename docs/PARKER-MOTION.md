# Parker in motion: the plan

Parker is Emma's cat in the furnished room. This page says how she moves, how a
visitor switches the floor lamp, what the page at `emma.austinwagner.org` serves
and what it costs. [PLAN.md](PLAN.md) owns the scope and
[ART-PLAYBOOK.md](ART-PLAYBOOK.md) the commands. Task status lives on the board.

Nothing here is built. The operator sees the first moving frames before any long
render.

## What a visitor sees

Parker lies in her chair and breathes. Now and then the tip of her tail lifts.
A tap beside her turns her head to that side; a tap on her earns a slow blink.
A tap on the floor lamp switches it off and on. No text and no buttons are
needed. Parker keeps moving under either `prefers-reduced-motion` setting, as
the Bear does; the still picture shows only until the first video frame can
play, and a first tap starts playback if the browser blocks autoplay.

## Movements

Her trunk, paws and haunch stay where they lie. The hollow of the pad
(`cat_chair._press`), the lamps that light her alone (`cat_room._key`), the room
and the camera therefore keep today's values, and planted paws need no solver.
Getting up, turning round and walking are outside this plan.

Clips play at 12 frames a second. Every movement goes out and comes back through
the same frames, starts and ends in the approved lying pose, and stays in its
own part of the picture, so breathing goes on while she looks round.

| Clip | What moves | Length | Frames to render | Largest step |
| --- | --- | --- | --- | --- |
| `breathe` | ribs, 1.5 mm | 2.5 s, 24 breaths a minute | 16 | 0.2 mm |
| `look-right` | head, 25 degrees to the right of the picture, slight nod | 1.25 s out, any hold, 1.25 s back | 15 | 3 degrees |
| `look-left` | head, 25 degrees to the left, where the lamp stands | as above | 15 | 3 degrees |
| `tail` | end of the tail, 30 degrees up | 1.25 s up and 1.25 s down | 15 | 4 degrees |
| `lids` | both eyes, open to closed | blink 0.5 s, slow blink 2 s | 9 (rest + 8 steps) | one eighth |

This makes 69 frames. An ear twitch is left for a second version: it needs a
control that the pose does not have yet.

Sleeping cats breathe about 21 times a minute and resting cats somewhat faster
([Ljungvall 2014](https://pmc.ncbi.nlm.nih.gov/articles/PMC11383104/)). A slow
blink is a few half blinks and then a longer narrowing or closing
([Humphrey 2020](https://pmc.ncbi.nlm.nih.gov/articles/PMC7536207/)).

A clip is a list of `Pose` values in `cat_motion.py`. `Pose` in `cat_pose.py`
takes two new fields: `breath` (rib expansion, zero at the neck, paws, tail and
pad) and `close` (uniform share of the resting eye opening closed from upper to
lower margin across the whole width of the eye).

## What was measured

Taken 2026-12-25 at fairy `a1f4e18` with Blender 5.0.1, OptiX and 2,600,000 hairs
on an RTX 3090 Ti. Other work ran on the machine, so the seconds are upper
values. Seven frames of the lying cat in the room were rendered, each 800x600
out of a 3840x2160 picture at 64 samples.

| Step | Seconds |
| --- | --- |
| Start of a session: skin and roots 123, first pose 101, room 69 | 293 |
| New pose for one frame | 85 to 156, mean 120 |
| Render of one frame, room kept in memory | 65 to 74, mean 69 |
| Render of one frame, room loaded again | 146 to 148 |

| Memory of the one session | GiB |
| --- | --- |
| Peak resident | 11.2 |
| Swap at the last reading | 8.2 |
| Resident and swap together at the last reading | 15.5 |
| Upper bound, both peaks added | 19.4 |
| GPU memory in use, less the reading after it ended | 4.2 |

One session made all seven frames and was stopped in the eighth, so memory was
read for the session and not for each clip. Growth from frame to frame was not read.

### Cost of each clip

These are the mean seconds above, in jobs of eight frames that each pay one
start. Peak memory is the session's figure, because every clip uses the same
room, skin and coat.

| Clip | Frames | Jobs | Time at 64 samples | Peak resident | Swap |
| --- | --- | --- | --- | --- | --- |
| `breathe` | 16 | 2 | 60 min | 11.2 GiB | 8.2 GiB |
| `look-right` | 15 | 2 | 57 min | 11.2 GiB | 8.2 GiB |
| `look-left` | 15 | 2 | 57 min | 11.2 GiB | 8.2 GiB |
| `tail` | 15 | 2 | 57 min | 11.2 GiB | 8.2 GiB |
| `lids` | 8 | 1 | 30 min | 11.2 GiB | 8.2 GiB |
| All | 69 | 9 | 4.4 h | | |

The final sample count is open, because grain decides it. The two right columns
are estimates: they let the whole render time grow with the samples, and scale
the graphics card alone by its Blender benchmark score (4,824 against 1,254, the
latter from a single benchmark).

| Samples | Measured card | RTX A2000 12GB, estimate | Frames an hour on the A2000 |
| --- | --- | --- | --- |
| 64 | 4.4 h, from measured means | 8 h | 8 |
| 192 | up to 7 h, estimate | 19 h | 3 |
| 768 | up to 20 h, estimate | 69 h | 1, with nothing to spare |

A job lasts at most one hour, so slower frames mean more jobs and more starts;
the hours include them. Clips render only the box that moves, which is under half
of the measured 800x600. The saving is not measured.

### What the frames show

- With her head turned 25 degrees and her tail raised, the coat follows the neck
  and tail. No hair stands apart from the skin, and the paws stay planted.
- Her coat is grainy at 64 samples and the grain changes with every pose. Between
  two frames a pixel on her resting haunch differs by 10 to 24 of 255, against
  about 1 in the fleece beside her. Averaged over patches of 8 pixels it
  differs by 2 to 4, so this is mostly grain and not moving hair. It would shimmer.
- A head turn of 4 degrees changes the picture only around head and neck. At 25
  degrees with the tail up, her flank also shifts by a few levels of 255.
- The same pose built and rendered twice gives the same picture in 99.98 percent
  of pixels.

Not measured: a frame at 192 samples or more, closed lids, a head turned
left, the lamp's share of the light, and any render on another card.

## The two known limits

### Comb direction at folds

The comb of each hair was compared with the skin under it between neighbouring
poses. No render is needed for this.

| Step | Largest change on the trunk | 99.9 percent stay under |
| --- | --- | --- |
| Head, 9 to 12 degrees | 29.6 degrees | 3.1 degrees |
| Head, 1 to 2 degrees | 9.1 degrees | 1.2 degrees |
| Breath, 0.5 mm | 61.0 degrees | 1.6 degrees |
| Tail tip, 20 to 30 degrees | 0 | 0 |
| Fold smoothing switched on, standing cat | 113.2 degrees | mean 15.0 degrees |

The reported jump came from recomputing `cat_roots.fold_smooth_flow` in 3D
space on every frame: besides the on/off switch between standing and lying
poses, lowering the chest onto the pad (`head-down`) aligns the underside skin
normal with the downward chest growth vector, producing a tangent-projection
singularity that flips over 1 percent of trunk hairs by up to 180 degrees in a
single step.

**Answer:** take each hair's smoothed comb direction once on the approved lying
pose (`ROOT_POSE = "curled"`), store all three components in its own triangle's
3D orthonormal frame (`cat_fields.encode_triangle_flow`), and carry them into
every other lying pose by reconstructing in the posed triangle's frame and
normalising to unit length (`cat_fields.transport_triangle_flow`,
`cat_roots.pose_hair_flow`). At `ROOT_POSE` the stored direction
`roots.ref_flow[rows]` is used directly with no round-trip so the approved room
picture stays identical to the last bit; standing poses (`pose.lying is None`,
including `facing`) keep `skin.flow[rows]`, and markings keep their own
`fold_smooth_shade` blending.

Because a hair's angle inside its own triangle is constant under triangle-frame
transport, the comb gate measures what the coat puts out in 3D space before any
GPU time is spent: from frame to frame, each trunk hair's tangent coat
direction is compared against the mean 3D turn of the skin within 10 mm around
it, using the room's own camera (`cat_motion.room_camera`) and the solid
pressed pad backing (`cat_chair.build_pressed_pad`, zero fleece-pile credit) to
separate seen from unseen hairs and triangles. Both seen and unseen counts are
recorded per step; at most 1 seen trunk hair in 1,000 may turn by more than 5
degrees against its surroundings, no seen hair-bearing triangle may turn over
(`n_a · n_b <= 0`) or shrink to nearly no area (`area_now / area_ref < 0.05`),
and the gate refuses if zero hairs or triangles are seen or if seen coverage
drops below half of the first step.

Closing the lids from 0.16 to 0.50 in one step turns 0.3 percent of all hairs by
more than 5 degrees, around the eyes, where skin does move. Lids are therefore
judged by eye and not by this gate.

Studios solve the same problem the same way. Groom is made at rest and moved by
the skin under each root
([Blender](https://docs.blender.org/manual/en/5.0/modeling/geometry_nodes/curve/operations/deform_curves_on_surface.html),
[Houdini](https://www.sidefx.com/docs/houdini/fur/guidedeform.html)). Pixar
reports that constraints on hair suffer when the mesh under them deforms
([Holding the Shape in Hair Simulation](https://history.siggraph.org/?p=82811),
abstract only). Our fixed triangle, barycentric weights and local-frame flow
transport do what Blender's node does; the node itself needs a UV map, which
this skin does not have.

### Changes after the build record

`assets/cat-sources/build-record.json` names a commit, and nothing notices when
`art/blender` changes afterwards.

**Answer:** one digest over the cat's Blender files. `cat_manifest.py` already
finds them by their imports. The digest goes into `build-record.json`,
`render.json` and each clip's record. `verify-cat` computes it again and fails on
a difference, and the clip renderer refuses to start.

## Grain

The approved picture was rendered at four times the width of a desktop view and
192 samples, so each visible pixel holds about 3,000 samples. A clip pixel at 64
samples holds 256 in the same view.

**Choice:** render one pair of neighbouring frames at 192 and 768 samples before
the long render, compose them over the room and pick the lower count at which the
haunch stays calm. The denoiser stays off, as the renderer already demands. A
frame that does not fit in a job of one hour is rendered in parts with different
seeds, and their light is averaged before the view transform. Everything outside
a clip's box comes from the still picture, so it cannot shimmer.

## Layers

From back to front:

1. The room with resting Parker, in two pictures: lamp on and lamp off. Lamp on
   is the approved picture.
2. `breathe`, a box on her flank.
3. `look-left` or `look-right`, a box on head and neck. `lids` lies on it while she
   faces forward.
4. `tail`, a box on the tail.

Boxes are opaque and carry the fleece and contact shadow behind her, so no edge
of fur is cut out. Each has a soft border of 24 pixels or more over the room.
The test box touched the right edge when she looked to that side, so the head box
extends at least 100 pixels further to the right.

The flank and head meet at the shoulder. The clip task compares one composed
frame with one rendered whole. If a seam shows, each look is rendered as one box
over the whole body with breath in it. That adds 32 frames, about 2 hours at 64
samples, and nothing else changes.

## The floor lamp

`Lamp["glow"]` already drives bulb, shade and light, and Cycles keeps the lamp in
its own light group beside `sun` and `sky`. Summed groups give the full picture
([Blender passes](https://docs.blender.org/manual/en/5.0/render/layers/passes.html)),
so one render yields both states. Each state goes through the AgX view on its own
and the page fades between the two finished pictures in 250 ms. Adding lamp light
in the browser would be wrong, because AgX is not linear.

The first step is one frame of the whole room at 1920x1080 with the groups apart.
It answers whether the lamp reaches Parker. The test compares lamp on with lamp
off over her box, in patches of 20 pixels.

| Result | Then |
| --- | --- |
| No patch differs by 2 of 255 or more | One set of clip frames serves both states. |
| Any patch differs by 2 or more | Parker is needed twice. |

Every clip frame keeps the lamp group from the start. Needing her twice then costs
no second render: download and decoded clip memory double, and the page fades the
boxes together with the room.

## Where long renders run

The dispatch queue has a closed list of job kinds, and none renders. A render
started from a login session has no memory bound. Long renders wait for one new
job kind in the existing dispatch, with no second runner.

| Property | Value |
| --- | --- |
| Memory limit | Set from the peak measured on the node itself, and no swap. Until then 20 GiB, from the upper bound of 19.4 GiB |
| At the limit | The job ends and reports it; the host does not swap |
| Free GPU memory needed | 6 GiB; one frame's session used 4.2 GiB |
| Length of a job | At most 8 frames and at most one hour, whichever comes first. Finished frames are kept, and the next job continues after them |
| Node | NVIDIA card with that much free, free memory for the limit, and not the active stack host |
| Priority | Below checks and services |

The stack host is excluded by its role when the job is claimed, because the role
moves. If the role arrives during a job, the job stops at once, in the middle of
a frame: the stack needs that memory in the same minute. The lost frame is
rendered again.

The only card that fits today is in the standby. About 9 of its 30.8 GiB are to
be protected for the stack, so a job of 20 GiB leaves almost nothing for a check.
The render task therefore measures the real peak there first. If a render and a
check do not both fit, a render runs only while no check does.

Search does not notice the render, because search runs on the active stack host
and the job never does. The renderer cannot push another
service into swap, because its own limit ends it first.

All frames and both room pictures come from the same kind of card. Whether two
cards agree in every bit was not tested.

### The two private inputs

The sculpt (11.5 MB) and the table of coat tones (18 KB) are derived from private
material. Their pinned hashes are public and the files are not.

- They stay out of git, the board, the wiki, job records and logs.
- Only the operator's account on the studio host reads them (mode 600 in a folder
  of mode 700).
- The job copies them over the private network into its own folder on the node,
  with the same modes, and checks both hashes before Blender starts.
- The folder is removed when the job ends, fails or is stopped. The job's report
  states that it is gone. A later sweep removes the folder of a job that was lost.

Nothing is copied before that task has its GO.

## The page

Emma uses the Bear's single `20:9` stage (`1600x720` logical stage, uniform fit
and centred on every screen) with the full width of the room on phones and
desktops alike, with no separate portrait phone crop. The room picture shows
first; `breathe` plays at 12 frames a second (~4.5 s per breath, ~13 breaths a
minute), followed by `tail`, lowered head, `lids`, looks, and floor-lamp shade
toggle.

The page is an entry in the companion registry (`820cac99`). It uses the Bear's
loader, cadence and entrypoint owners with Emma's asset root. A missing pack shows
the still room and never the Bear's art.

### Hosting

- **Hostname:** `emma.austinwagner.org`. It has no DNS record yet. It needs one
  proxied record to the existing tunnel and one ingress line.
- **Origin:** the existing static origin `bear-files` gets a second server name
  with its own read-only tree. A copied service would be a fork. The tree has its
  own entry and list of allowed files in the session mirror.
- **Mirror cutover on both stack hosts:** the session mirror refuses a pull that
  deletes more than 50 percent of a tree's files (`deletesAtMostPercent=50`).
  Any Emma release that replaces more than half of the mirrored files (for
  example renaming media or retiring a layout) must first inspect the exact
  deletion list with `--dry-run` and then run `session-mirror-pull --source
  ziggurat --node ziggurat --accept-deletions emma-app` for **both** stack hosts
  — once for the active host (without `--standby`) and once for the standby host
  (with `--standby`) — verify SHA-256 parity on both hosts against `dist-emma`,
  and confirm the next scheduled `standby-mirror-pull-ziggurat` hub run exits 0,
  so a stack move never serves a stale tree.
- **Bear unchanged:** the hash of every file served at `bear.austinwagner.org` is
  the same before and after.
- **Served check:** fetch every file in the version list through the public name
  and compare it with the build. A second request must hit the cache, HTML must
  not be cached, a stale version and an unknown path must answer 404, and the
  page must start in a phone and a desktop browser.
- **Rollback target:** the previous tree, kept as `.dist-emma-rollback` beside
  `dist-emma`, as in [LETTER-LIVE.md](LETTER-LIVE.md). For the first release it is
  the MCPs commit before the ingress line; reverting it takes the name off the
  air and leaves the Bear alone.
- **Nothing private:** the build copies named files only. It fails on any other
  file and on picture metadata, because Blender writes file names, dates and
  scene names into its PNG files.

## Order

| Step | Deliverable | Task | Repository | Waits on |
| --- | --- | --- | --- | --- |
| 1 | Clips and their renderer, with the source digest and the comb gate | `f48e2eb8` | fairy | none |
| 2 | Bounded render job | `a4ee94e8` | API, MCPs | none |
| 3 | First moving frames for the operator | `43237fd1` | none | 1, 2 |
| 4 | Floor lamp: test frame, then two room pictures | `0c33894a` | fairy | 1, 2 |
| 5 | Web frames and pack check | `53ed615f` | fairy | 1, 4, `820cac99` |
| 6 | Emma's page | `b2417c01` | fairy | 5, `820cac99` |
| 7 | Long render | `84a35958` | none | operator's yes on 3; 4 |
| 8 | Emma's origin and release | `5e01cf54` | MCPs, fairy | 6, 7, and the manager's word to go live |

## Choices

| Question | Recommended | Why |
| --- | --- | --- |
| Does the trunk move? | No | It keeps the approved picture, hollow and lamps. |
| One box or several? | Several | Breath continues while she looks, with 32 fewer frames. |
| Ear twitch in the first version? | No | It needs a new control and is not needed to judge the motion. |
| Sample count? | Decided by one pair of frames | Grain cannot be judged from 64 samples. |
| Own web service? | No | One static origin already has the cache and version rules. |
