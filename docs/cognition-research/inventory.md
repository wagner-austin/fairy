# Cognition inventory: what decides her behavior today, and what came before

Board task `4c2b83db` (filed first as `1c27371d`), under goal `bdc36996` ("Fairy lives her own
life, not a script"). This is the cognition side of the operator's 2026-11-27 FAIRY brief: what
she decides to do. How she is drawn and animated is board task `fa076f1f`'s report in
`docs/animation-research/`; the two sessions agreed that split on 2026-11-27. Nothing here
changes code. Every claim names the file it was read from, at these commits:

| Repository | Commit | What was read |
| --- | --- | --- |
| fairy | `050df8e3ecdd49149b0c4a16cbae3db0091fa219` | `app/src` (identical to `10d8d03` there), `docs/PLAN.md`, `docs/2D_STUDY.md` |
| API (TankpitBot) | `ddc13599cf83dbbd5d27dede75ad0be3c7e33c6c` | `clients/TankpitBot/docs/bot-control-model.md`, `bot-hfsm-refactor-plan.md`, `src/tankpit_bot/bot/ai/` |
| osrs-lab | `4b9df955c1573ff80b4cc658472fc16bfcd7816d` | `PLAN.md`, `brain/RUNTIME.md`, `brain/SKILLS.md`, `brain/src/main/java/org/osrslab/brain/` |
| MCPs | `d99a3b17dd9d7143391e48e088762be9a33c1e27` | `packages/db/src/agent-tasks/`, `packages/session-audit/src/session_audit/compact.py` |

**Unverified** marks a statement not measured or read in full for this inventory.

## 1. The three behavior machines in fairy

fairy has three pages, and each has its own machine. None shares state with another.

### 1.1 The storybook: `Sequence` (the current implementation)

The operator named `storybook.html` the current and latest implementation on 2026-11-27 (ruling
`5a332707` on board task `1c27371d`). The page moonstone served that day loads the Reels
environment film and the `turns-v2` head sheet, so it is the post-`eab27f8` code read here.

- **What it chooses.** `app/src/storybook/sequence.ts` L2 declares ten `Moment`s (away, watch,
  doze, wake, turn, face, blink, glance, hello, return). L19 weights three idle activities
  (watch 55, turn 30, doze 15) and L20 two expressions (blink 65, glance 35). `choose()` (L22-32)
  draws a weighted pick that excludes the previous pick from the same list. `next()` (L82-99)
  is the transition table: away chooses an activity, a turn ends in face or doze, face chooses
  an expression, everything else returns to away.
- **How touch preempts.** `tap()` (L64-80) never restarts a greeting in progress (`hello` or
  `pending` returns at L65). From watch it turns from the current head frame (L66-70); from doze
  it wakes from the current eyelid phase (L71-75); otherwise it queues a greeting.
- **What it emits.** `pose` (L44-48) gives one atlas frame and its duration; `headTransition`
  (L50-56) gives a smoothstepped blend between two head frames during the last turn intervals.
  `step(ms)` (L101-111) advances elapsed time and refuses a step outside 0 to 60,000 ms.
- **What it can physically perform.** `app/src/storybook/figure.ts` `drawFigure` (L27-48) draws
  one held seated body every frame, a head from the registered 7-layer head atlas
  (`turns.ts`), and eyelid patches for frames 7, 8, 9 and 11. The scenery is one 12-second
  baked film (`environment.ts`); `docs/2D_STUDY.md` L236-239 says a scenery or geometry change
  needs a new export. So the repertoire is: look away, look partway toward the rain, turn to
  face the viewer, blink, two faint glances, close the eyes and reopen them, and breathe
  (`figure.ts` L29). She cannot stand, walk, gesture, hold anything or move in the scene.
- **Randomness and time.** `Sequence` takes an injected `random` (L42) and elapsed milliseconds,
  so it already replays deterministically from a seed. `entry.ts` L21-31 drives it from
  `requestAnimationFrame` with each delta capped at 100 ms.
- **Memory.** Two fields: the previous activity and the previous expression (L39-40). Nothing
  persists across a reload.

**Where a decision layer connects.** At `next()` and `choose()`: a decision layer replaces the
weighted pick with its own choice of `Moment` and duration, and `tap()` becomes one input among
several. `drawFigure` and the head atlas stay as they are. Board task `fa076f1f`'s
`docs/animation-research/runtime.md` L69-70 agrees: a storybook rig takes its body intent from
`Sequence` or its replacement.

### 1.2 The 3D trial: `Behavior` and `Performance`

- **What it chooses.** `app/src/character/behavior.ts` L3-6 declares eight activities (rest,
  look, turn, walk, takeoff, fly, land, react). In rest, the idle choice is a counter, not a
  weighted or contextual pick: `choice` increments and `choice % 4` selects takeoff (2), a walk
  to a destination computed from `sin(choice * 2.4)` (0), or look (1, 3) (L94-103). The next
  idle time is `clock + 4 + choice % 3` seconds (L70).
- **How touch preempts.** `move()` (L45-51) and `react()` (L53-60) set `quietUntil = clock + 25`
  (L48, L56), suppressing autonomous choices for 25 seconds; an airborne request lands first
  (L49, L57); a reaction in progress refuses another (L54).
- **What it can perform.** `app/src/character/performance.ts` L30-39 maps activities onto
  Quaternius clips (idle, walk, jog, jump start, jump loop, jump land, interact, dance) through
  one `AnimationMixer`; `react()` alternates greeting and dance (L96-102). `attention.ts` layers
  gaze on the neck and head bones after the clips. The operator rejected this character's look
  as a stock adventurer (`docs/PLAN.md` L163-177).
- **Time.** `step()` (L103-114) runs fixed 1/60 s substeps, capped at 60 s of catch-up.
- **Where a decision layer connects.** At `Behavior.step`'s rest branch (L90-104) and at
  `move()` and `react()`, which `performance.ts` already wraps.

### 1.3 The Pixi home: `pose` and `travel`

`app/src/puppet/motion.ts` L1-15 states it outright: a pure function of time and the last tap.
It keeps no state: a 3 Hz wing flutter, a 2.5 s hover, a blink every 4 s, and a 1.2 s wave on a
tap. `app/src/navigation.ts` L29-34 plans a glide to a tapped point. `app.ts` L87-95 wires the
two taps. It makes no choices at all. `docs/PLAN.md` L275-279 calls it the implementation
being replaced.

- **What it can perform.** The cut-out pieces PLAN.md L275-279 lists (a body with a resting arm,
  two head images, two wing pieces and a separate waving arm) support the flutter, the 10 px
  hover over a 2.5 s breath, the 0.15 s blink, and the tap wave with its head tilt, hop and wider
  wing beat (`motion.ts` L10-14), plus the glide to a tapped point. Nothing else.
- **Where a decision layer connects.** Nowhere: this page is being replaced, so no decision layer
  is planned for it. Its only inputs are the clock and the last tap, and a layer added here
  would drive pieces PLAN.md retires. The live page's seam is `Sequence` (section 1.1).

### 1.4 What PLAN.md already proposed

`docs/PLAN.md` § Architecture proposes world clock and needs, goal scoring, a capability-checked
planner, a nested state machine that resumes, a reflex arbiter, a clip machine and a renderer,
and § What to reuse (investigated 2026-11-21) already reads osrs-lab's `Contracts.java`,
`Coordinator.java` and `SequencePlanner.java`, Rabbit's input arbiter and Zamanda. None of that
pipeline exists in code: the storybook has only the arbiter-like tap preemption and the clip
machine. Board task `88c71d62` tests that proposal against the alternatives.

## 2. moonstone: what she can sense and show

Measured over ssh from ziggurat; moonstone's clock read 2026-11-27T20:10:23Z.

| Question | Command | Output | Reading |
| --- | --- | --- | --- |
| Board | `cat /proc/device-tree/model; free -h` | `Raspberry Pi 4 Model B Rev 1.5`, 7.0 GiB total | Pi 4, 8 GB, aarch64, NixOS 26.05 |
| Audio capture | `cat /proc/asound/cards; ls /dev/snd \| grep -c 'c$'` | vc4-hdmi-0, vc4-hdmi-1, bcm2835 Headphones; `0` | playback only, no microphone |
| USB devices | `lsusb` | root hubs, VIA Labs hub 2109:3431, Linux Foundation multifunction composite gadget 1d6b:0104 | no USB audio or camera; whether the touchscreen's USB touch controller is among these is **unverified** |
| Camera | `ls /dev/video* /dev/media*` | no such file | no camera device |
| Light, proximity | `ls /sys/bus/iio/devices \| wc -l` | `0` | no IIO sensor |
| Display | `cat /sys/class/drm/card1-HDMI-A-1/status` | `connected` | a display on HDMI-A-1 |
| Browser | `ps -eo comm= \| grep -i -E 'chrom\|firefox\|cage\|weston\|cog\|wpe'` | nothing, of 147 processes | no kiosk running |

So today she has no input from the room except touch, and touch on the physical panel is itself
unverified. Every perception stream (board task `a47622ac`) starts from hardware the operator has
not chosen to buy. Board task `fa076f1f`'s `runtime.md` separately measured video decode and
skinning cost on moonstone with tools fetched for that run only.

## 3. Predecessors: what shipped, and what transfers

The brief's lineage is Tankpit, then the OSRS lab brain, then a general fairy runtime, with the
board's coordination code as a further predecessor. These are Python, Java and TypeScript in three
repositories, so nothing is shared as code: what transfers is a contract (types, lifecycle rules,
invariants and their tests) re-expressed in fairy's TypeScript.

### 3.1 Tankpit bot (API `clients/TankpitBot`)

| Primitive | Where | Status | What transfers to fairy |
| --- | --- | --- | --- |
| Durable top-level mode with substate, chosen once and held until an exit condition | `src/tankpit_bot/bot/ai/mode_controller.py` (`set_ai_mode` L39, `clear_ai_mode` L20, `apply_mode_to_decision` L91); `src/tankpit_bot/types/modes.py` L38, L47 | shipped: `bot-control-model.md` § Durable Mode Migration; HFSM plan phases 3 to 5 "structurally complete" | an activity owner that persists across ticks, so a fresh reading cannot flip her intent every frame |
| Entry and exit gates with hysteresis (enter below one threshold, exit above another) | `src/tankpit_bot/bot/ai/mode_gates.py` (`should_enter_collect` L25, `should_exit_collect` L102, `should_enter_hunt` L230, `should_exit_hunt` L418) | shipped | needs (sleep, comfort, curiosity) that switch activity on separate enter and exit thresholds, which prevents dithering |
| Committed intent: a plan object with a validity check, a completes-here test and one sanctioned release path that records a reason | `src/tankpit_bot/bot/ai/intent.py` L1-35 (`validate_collect_plan` L345, `release_collect_plan` L309, `plan_completes_here` L292) | shipped for collect plans; its docstring says phase 2 (hunt plans) extends it | an activity she commits to, abandoned only with a recorded reason, so churn is measurable |
| Tick order: observe, resolve the in-flight action, block replanning while it resolves, decide, execute one command | `docs/bot-control-model.md` § High-Level Shape and § Tick Flow; `src/tankpit_bot/bot/tick_loop.py`, `executor.py` | shipped | one in-flight performance at a time; no new decision while a transition resolves |
| Facts owned by the layer that owns them, no executor veto | `bot-control-model.md` § Execute | shipped (the old veto was removed as the cause of silent rejection loops) | the performance layer reports what it cannot do; the decision layer never proposes it |
| Manual pin overriding arbitration | `bot-control-model.md` § Durable Mode Migration (`manual_mode`) | shipped | an operator override of her activity for testing |
| Retiring old arbitration paths | `docs/bot-hfsm-refactor-plan.md` § Phase 6 | in progress as of 2026-04-05, per its own text | nothing; a reminder that a migration leaves compatibility state behind |

The HFSM plan's phase text before 2026-06-24 is historical: `RECOVER_FUEL` and
`RECOVER_EQUIPMENT` were collapsed into `COLLECT` (plan L18-31).

### 3.2 OSRS lab brain (osrs-lab `brain/`)

| Primitive | Where | Status | What transfers to fairy |
| --- | --- | --- | --- |
| Capability with requires, adds and removes; versioned catalog; observation with session and revision; proposal naming its revision and catalog | `brain/src/main/java/org/osrslab/brain/exec/Contracts.java` (L9-55) | shipped code, tested | the typed action catalog a planner or a language model proposes from; a proposal tied to the observation it was made on |
| Coordinator: validates a whole proposal before any action, refuses a stale observation, a changed session or unmet prerequisites, one owner, bounded actions and outcome deadline | `exec/Coordinator.java` (modes and phases L18-19, `accept` L74 onward) | shipped code, tested | stale-reply rejection for the optional interpreter; whole-plan validation before she starts an activity |
| Runtime with an epoch per connection and a revision per distinct tick; identical snapshots do not renew freshness; reconnect never auto-activates | `exec/SkillRuntime.java`; `brain/RUNTIME.md` § Runtime ownership | shipped code; `RUNTIME.md`'s live run is a historical checkpoint of 2026-10-30 whose native executor `PLAN.md` calls retired | epochs on restart and on an interpreter reconnect; a frozen input must not look fresh |
| Planner interface: `select`, `halt`, `interrupt`, `recover`, `answer`, `unsent`, `reset`; it never dispatches | `activity/SequencePlanner.java` (L10-96) | shipped interface | interrupt and resume, recovery after a timed-out performance, forgetting a step that never started |
| Bounded sequences: next objective only after verified completion; action and tick limits; no retry of a failed prerequisite | `exec/SkillSequence.java`; `brain/SKILLS.md` § Shared execution | shipped code; the 30-action and 300-tick limits are the preview's settings | completion evidence for an activity; a cap on retries so a stuck activity is abandoned, not looped |
| General reasoning planner from instructions to a typed goal graph | `PLAN.md` § Architecture decision | **proposed, not built**: "the general reasoning planner remains proposed" | nothing yet; the fairy interpreter (board task `a47622ac`) would be the first instance |

Two design limits `docs/PLAN.md` § What to reuse already records: the brain is one bounded run
that stops on failure, while she runs forever and falls back to an idle; and its facts are
booleans, while needs require a scored layer.

### 3.3 The board's coordination code (MCPs)

The brief asks for a lightweight local analogue, not a swarm of language models. Each row is a
mechanism of the board that has a single-character counterpart.

| Primitive | Where | Status | Local analogue |
| --- | --- | --- | --- |
| Goals with a stated why; at most three active per room, under one advisory lock; no live task under a closed goal | `packages/db/src/agent-tasks/goals.ts` L1-20 | shipped | at most a few active objectives, each with its reason; an objective cannot close while an activity serves it |
| Split after three distinct workers fail to close a task; a retake by the same worker does not count | `packages/db/src/agent-tasks/split-due.ts` L1-30 (`SPLIT_CLAIM_THRESHOLD = 3`, L44) | shipped; its header records task `5b4bfd8d`, claimed 12 times with 109 posts | after a bounded number of failed attempts at an activity, decompose or abandon it instead of retrying, and do not count a resumed attempt as a new failure |
| Atomic claim with a lease that lapses | `packages/db/src/agent-tasks/claim.ts` L1-6 | shipped | one owner per activity; an activity that overruns its lease is reclaimable by the arbiter |
| Closure checked by a program, not by the worker's say-so | `packages/db/src/agent-tasks/audit-verifier.ts` L1-17 | shipped | completion is decided from observed evidence (the object moved, the light went off), never from the activity's own claim |
| Narrow content gates that refuse only the unambiguous case | `packages/db/src/agent-tasks/closure-gates.ts` L1-20 | shipped | validators that refuse only what is certainly wrong, so they do not become a second planner |
| Append-only trail of posts and status changes | the board's thread model (`task_post`, `task_events`) | shipped | an append-only episodic log; consolidated summaries are new rows, never edits |
| Compaction with a measured effect, then a resume | `packages/session-audit/src/session_audit/compact.py` L1-45 | shipped | memory consolidation that is measured (the store is smaller and the decisions it drives are unchanged) and keeps the activity running |

What does not transfer: the board's actors are language-model sessions, its audit is a separate
process, and its time scale is hours. Her arbiter, memory and completion checks run in one
process every frame, and the evaluation harness (board task `b0440db3`) plays the auditor's role
offline.

## 4. What is missing

- No needs, objectives, affect, memory, relationships or world state exist in any page. The
  storybook remembers two previous picks and nothing across a reload.
- No sensed input exists beyond touch. moonstone has no microphone, camera or sensor, and the
  physical touch path is unverified.
- No simulated world exists: the storybook's rain is a fixed 12-second film with no consequence
  for her. Weather, daylight, shelter and objects are absent.
- No interpreter, schema or provider choice exists. `docs/PLAN.md` open decision 4 lists a new
  Anthropic key, the Gemini key or another provider; the brief names DeepSeek.
- The storybook's repertoire (§1.1) cannot show most of what the brief asks for (an umbrella,
  walking, a shrug, a wave). That depends on board task `fa076f1f`'s route prototypes
  (`51e841c5`, `25893817`, `b80db936`), not on cognition.

## 5. Unverified assumptions carried forward

- That the touchscreen's touch controller enumerates on USB once attached (§2).
- That moonstone can run a kiosk browser at usable frame pacing with a live character; board task
  `fa076f1f`'s `runtime.md` lists this as unmeasured.
- That the Tankpit, OSRS and board mechanisms keep their properties when re-expressed in
  TypeScript; each would need its own tests in fairy.
