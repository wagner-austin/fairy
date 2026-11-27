# Predecessor: the Tankpit bot, read in full

Board task `39e57c0a`, under goal `bdc36996`. The inventory (`inventory.md` § 3.1) read three of
the bot's 52 decision modules; this page reads all of them, plus the tick loop, the executor and
the completions code, so the architecture task `88c71d62` can compare HFSM plus utility
arbitration against what this code actually does. Nothing in API changes.

Pinned at API `ddc13599cf83dbbd5d27dede75ad0be3c7e33c6c`. Paths are under
`clients/TankpitBot/src/tankpit_bot/` unless they start with `docs/` or `tests/` (both under
`clients/TankpitBot/`). `bot/ai/` holds 52 Python modules (17,514 lines, `wc -l`), and
`tests/bot/ai/` holds 88 test files of the 632 under `tests/`.

How it was read: every module's docstring in full; the source of every module this page cites
by line; and the tests named in § 7. A module listed in § 8 but cited nowhere else was read at
its docstring and signatures only, and its row says so. **Unverified** marks a claim not checked
against source or tests.

## 1. What "HFSM plus utility" means in this code

There is no cross-mode utility function. The top level is a two-mode durable owner chosen by
ordered predicates with hysteresis. Inside each mode is a priority cascade of rungs, and only
inside a rung are candidates ranked, by lexicographic sort or by an argmax over one formula.

- **The owner.** `bot/ai_strategy.py` `_select_owner_mode` (L197-273) picks `HUNT` or
  `COLLECT`, in this order:
  1. During wind-down, finish a live kill, or end the session if stocked, or collect (L239-259).
  2. A gatherer always collects (L260-265).
  3. A held mode stays unless its own exit gate fires (L266-270).
  4. Otherwise enter `HUNT` if its entry gate passes, else collect (L271-273).
- **Hysteresis.** The entry and exit gates differ on purpose. `bot/ai/mode_gates.py`:
  - `should_enter_hunt` (L230) requires full fuel and full stock;
  - `should_exit_hunt` (L418) fires only when a `COLLECT` trigger does: fuel at the low floor,
    or reserves below their break thresholds (`should_enter_collect` L25, L51-57).
  - The docstring at `ai_strategy.py` L204-207 states why: "fighting down from cap does not
    thrash ownership."
- **The manual pin.** `resolve_owner_from_manual` (`mode_controller.py` L116) lets the operator
  pin `HUNT` or `COLLECT`, or hold with `UNSET` (`ai_strategy.py` L76-84, L173-175).
  `bot/control.py` delivers the pin to a running fleet bot as a file read at the top of each
  tick.
- **The decision context feeds every rung and arbitrates nothing.** `bot/ai/context.py`
  `DecideCtx` (L40-49) is built once per tick (`ai_strategy.py` L85-96) before the owner is
  chosen (L97):
  - It reads the map answer stamp before its dots, so every step sees one consistent pair
    (L99-109).
  - It computes the settled-knowledge floors (L118-125), the rank-scaled fuel reserves
    (L132-147), the desired equipment (L152) and the expired kill and block lists (L154-160).
  - Every rung reads that one snapshot rather than re-deriving it. A copy with a replaced AI
    state is built through the same constructor (L203-215).
  - Every rung returns through `make_decision` (L223-260), which wraps a mode, a score and a
    `ReasonKind` into a `BehaviorScore` and the tick's `TickDecisionDict`. At the pin 20 other `bot/ai`
    modules call it.
- **Tactics supplies thresholds, not choices.** The `bot/ai/tactics.py` docstring (L1-5) says it
  decides when to radar, when to open the map and which equipment is active. At the pin it holds
  three pure functions and no radar or map decision. Those decisions live in the rungs, for
  example `combat_prep.open_map_for_target` (L115) and `resource_search._open_map_for_dots`
  (L417). The three functions are:
  - `combat_radar_min` (L12-31): the radar floor, capacity minus 5. It is read by the HUNT gates
    (`mode_gates.py` L221, L410) and by the forage frontier (`forage_frontier.py` L153).
  - `wartime_inventory_ready` (L44-65): the 80% weapons and 50% radar bar. It is read by
    `mode_gates.py` L403 and `tick_body.py` L327.
  - `compute_desired_equipment` (L68-100): radar always on, dual and homing shots while stocked.
    It is read only through `context.py` `compute_equipment` (L297-313).
- **The score is a label, not a utility.** `BehaviorScoreDict.score` (`bot/ai/scoring_types.py`
  L71-92) says "Higher wins", but no code compares two scores:
  - every collect rung passes the constant `COLLECT_SCORE = 925` (`bot/ai/collect_common.py`
    L22);
  - the only reader is the executor, which logs it and records it in the decision ledger
    (`bot/executor.py` L521-552).
  - The real explanation surface is `ReasonKind` (`scoring_types.py` L22-68), a closed
    vocabulary of 40 reasons rendered by `render_reason` (L129-147).
- **Where ranking happens.** Within a rung, never across modes:
  - The fuel larder: an argmax of `(confidence, gain * walkable / cost)` (`bot/ai/larder.py`
    L359), where a 900 at 25 tiles beats a 300 at 10 only when the deficit is large (docstring
    L1-10).
  - Threat order: a six-part tuple, (priority tier, fleet assist, pays points, distance,
    finish, age) (`bot/ai/threat_primitives.py` L198-247).
  - Exploration: a tuple, (is current, has failed, already scanned, nearer reveal)
    (`bot/ai/movement_exploration.py` L121-142).
  - The forage frontier: (distance ring, richer composition, distance)
    (`bot/ai/forage_frontier.py` L186-243).

So the honest name for this architecture is a **durable-mode HFSM with gated hysteresis and
ranked rungs**. A weighted utility arbitrator that trades needs off against each other has never
been built here. The bot never needs one because it has two modes, and fuel and stock decide
between them.

## 2. How one tick runs

`bot/tick_body.py` `_tick_once` (L83-246) is the whole cycle:

1. **Sync** the wire, and end the session if the wire has gone silent (L90-91).
2. **Read state.** Without a self state, wait for respawn (L106-108). On the bot's own death,
   reset beliefs and wait (L121-123, `_handle_own_deactivation` L439).
3. **Gate.** No decision until the state machine is ready (L126-127), while an action is in
   flight (L128-129), or while shot feedback is pending (L142-143). A planned step is never
   replaced while the last one is resolving.
4. **Decide.** `ai_strategy.decide` runs once (L166-175).
5. **Claim.** A collect plan must hold the container's fleet claim file before dispatch
   (L182, `bot/tick_claims.py` L53).
6. **Execute.** The executor dispatches one primary command and at most one secondary (L197).
7. **Commit on dispatch.** AI state is persisted only if the command was sent (L202-203), so a
   refused command leaves no speculative state behind.

The tick never blocks forever:
- `bot/tick_loop_actions.py` `has_in_flight_action` (L92-117) waits per action kind.
- A stall gets a per-kind budget, with the standard 10 s raised to 20 s for fuel-zero moves on
  measured latency (L56-70).
- `bot/completions.py` closes an action only on an authoritative server signal (landing, position
  reached, radar answer, container consumed; docstring L1-6, `_maybe_complete_*` L173-272).

## 3. How it treats humans and greetings

This is the part closest to a companion:

- **Who is human.** `bot/ai/humans.py` classifies by name, because the wire never says who is
  human (docstring L3-9): practice bots are `<color>-<n>`, while humans carry account names or
  `guest`. The test is `protocol/naming.py` `is_human_name` (L39), called at `humans.py` L69 and
  L86.
  - `threat_priority_tier` (L72-88) ranks a configured account first, then any human, then bots.
  - `is_human_rank_protected` (L41-69) spares humans outside a configured rank window. An
    unsynced rank defaults to 0, "briefly spared rather than briefly attacked" (L56-58).
- **Consent from evidence, never from guesswork.** `threat_primitives.py`
  `human_combat_consented` (L124-157): a human may be fought only after one of these signals
  arrives over the wire:
  - they chatted this session;
  - they shot the bot;
  - they consented to a same-color teammate.

  The ruling it encodes is quoted at L127-129: "we were gonna kill a defenseless human there."
  An unconsented human is never acquired. The bot instead makes one stand-off visit, a few tiles
  away and never adjacent, so both sides can see each other (`bot/ai/hunt_acquire.py`
  `_greeting_approach` L295-335).
- **The greeting.** `bot/ai/greeting.py` `attach_human_greeting` (L86-136):
  - It says HELLO once per tank id, only when the human stands in the bot's visible viewport
    (L40-83).
  - The id is latched in `greeted_tank_ids` and never retried on silence, because the server
    mutes after rapid chat (docstring L18-21).
  - The greeting is not a mode. It rides as a secondary command on whatever decision either
    owner made (L108-136, attached at `ai_strategy.py` L114 and L132), so a collect-owned
    arrival tick still greets.
  - It never displaces a planned secondary command (L109-110).
- **What survives a death.** `bot/ai/types.py` L405-441 resets every tactical belief on
  respawn. These survive: the session scorecard, the wind-down flag, and the two social maps,
  `greeted_tank_ids` and `visited_tank_ids`: "dying to a human must not schedule a fresh HELLO".

**For fairy:**
- Relationship state is a book of observed events: who spoke, who acted. It is never inferred.
- Social memory outlives tactical memory.
- A greeting is an overlay on the current activity, not an activity of its own.
- One thing to invert: the bot's once-per-id latch is exactly the canned greeting the brief rules
  out. Fairy's greeting should be a function of the relationship and the time since the last
  meeting, not a per-person flag.

## 4. Threat, escape and exploration

- **Threat** is three modules, layered:
  - `threat_primitives.py`: freshness windows, the enemy predicate, the consent gate, the sort.
  - `threats.py`: the per-tick viewport scan, and pursuit of a target that stopped broadcasting.
  - `threat_acquisition.py`: choosing a new target, with named rejection reasons such as
    `human_not_consented` (L114-115).
- **Escape is an obligation that persists.** `bot/ai/escape_policy.py`:
  - `escape_required` (L15-31) holds a committed break until fuel recovers, or while three or
    more hits landed in the window.
  - `escape_hop_permitted` (L34-84) prices the escape's own exposure, and rejects landings
    within 16 tiles of the held target or of any fresh attacker.
  - `bot/ai/combat_break.py` leaves a losing fight on a projection of how the fight is going,
    not a fuel threshold. Its docstring records why: a static threshold tripped too late in the
    2026-07-28 attrition run (L1-30).
  - The fairy analogue is fear or discomfort that persists until the cause has passed, and that
    weighs the cost of fleeing.
- **Exploration seeks staleness, and records why counting visits failed.** `forage_frontier.py`
  docstring L3-32:
  - A learned atlas of "hotspots" turned out to be dwell bias. Tiles were hot because sessions
    had looked at them, which sent more sessions back to look, which made them hotter. Measured
    over 7,635 pickups across 50 runs, spawning was flat.
  - The replacement hops to the nearest unlooked-at block, with visit tombstones that expire
    (`_prune_visits` L157-165).
  - Its learned prior uses "fractions, never visit counts, so it cannot re-grow the atlas's
    dwell bias."

  This is the brief's "emoji feedback loop" (self-generated behavior becoming evidence of a
  preference), already measured and fixed in a shipped system. The fairy rule follows directly:
  she may learn a preference only from outcomes she observes, never from how often she chose
  something, and attention marks decay.
- **Commitment across a two-step action.** `forage_frontier.py` latches the chosen goal so a
  teleport's map-open beat cannot re-plan it away (docstring L28-32). `bot/ai/intent.py` makes
  the collect plan an object with three parts:
  - a validity check, `validate_collect_plan` (L345);
  - a completes-here test, `plan_completes_here` (L292);
  - one sanctioned release path that records why, `release_collect_plan` (L309).

## 5. What failed or was retired, and why

- **Flat per-tick priority planning.** It was replaced by durable modes because it was "bad at
  durable intent, clean interruption/resume behavior, multi-step recovery loops"
  (`docs/bot-control-model.md` § What This Model Is Bad At). That is the same failure the
  brief describes as obsession and flicker.
- **Separate recovery modes.** `RECOVER_FUEL` and `RECOVER_EQUIPMENT` were collapsed into
  `COLLECT` on 2026-06-24: "each mode opportunistically grabbed the other kind; the cascades were
  near-duplicates" (`docs/bot-hfsm-refactor-plan.md` L18-31). The phase text below that note is
  historical.
- **Phase 6, retiring the old arbitration paths.** "In progress" as of 2026-04-05 (plan L497-509).
  Test names still carry the retired modes, for example
  `test_hunt_mode_switches_to_recover_fuel_when_recovery_takes_priority`
  (`tests/bot/ai/test_mode_lock.py` L51), the compatibility residue the phase names.
- **Deleted overrides, each with its reason:**
  - The 2026-07-13 adjacent-enemy override silently outranked the low-fuel break, and was
    deleted (`ai_strategy.py` L209-214).
  - The container blacklist had no writer in the repository's history (`collect_common.py`
    docstring).
  - The equipment atlas fed on dwell bias (§ 4).

  Each deletion shows a rule outranking a protective gate, or a memory with no producer. The
  fairy architecture has to test for both.

## 6. What fairy reuses as contracts

Contracts mean types, lifecycle rules, invariants and their tests, re-expressed in TypeScript.
No Python is shared.

| Tankpit mechanism | Where | Fairy contract |
| --- | --- | --- |
| Durable owner with separate enter and exit gates | `ai_strategy.py` L266-273; `mode_gates.py` L25, L102, L230, L418 | an activity is held until its own exit condition; entry and exit thresholds differ, so a need near its threshold cannot flip her back and forth |
| Ordered rules above, ranking only within a rung | § 1 | arbitration is ordered and explainable; ranking (by tuple or argmax) chooses among options of one kind |
| A closed reason vocabulary on every decision | `scoring_types.py` L22-68, L129-147 | every choice carries a typed reason, which is what a seeded replay and the metrics in `b0440db3` read |
| No new decision while an action resolves; per-kind stall budgets | `tick_body.py` L128-129; `tick_loop_actions.py` L56-117 | one in-flight performance; a stalled one times out with a recorded reason |
| Commit state only when the action was sent | `tick_body.py` L202-203 | a refused or interrupted performance leaves no speculative memory |
| Completion on an authoritative signal | `completions.py` L1-6 | an activity is complete when the world model shows its effect, not when an animation ends |
| Committed plan with a validity check and one recorded release | `intent.py` L292, L309, L345 | she abandons an activity only with a reason, so churn is measurable |
| Consent and relationship from observed evidence | `threat_primitives.py` L124-157 | relationship updates only from sensed events (spoke, touched, came back), never from inference |
| Social memory survives a reset of tactical belief | `types.py` L405-441 | a restart clears plans and percepts, but keeps identity, relationships and history |
| Overlay behavior on any owner's decision | `greeting.py` L86-136; `ai_strategy.py` L114, L132 | gaze, expression and acknowledgement layer over whatever she is doing |
| Staleness-seeking exploration; expiring tombstones; fractions, not counts | `forage_frontier.py` L3-32, L157-165, L186-243 | curiosity prefers what she has not seen lately; attention marks decay; preferences never learn from her own choice counts |
| Escape as a held obligation priced against its cost | `escape_policy.py` L15-84; `combat_break.py` L1-30 | fear holds until its cause passes, and fleeing weighs its own cost |
| Manual pin by file at the tick boundary | `control.py`; `mode_controller.py` L116 | an operator or test override of her activity, applied between steps |

What does not transfer: the game protocol, combat doctrine, ferry and mine mechanics, fleet
claim files (`tick_claims.py`; one fairy has no fleet), and the session wind-down (she has no
session end).

## 7. Tests that hold these behaviors

| Behavior | Test |
| --- | --- |
| Entry needs full fuel and stock; exit follows recovery triggers | `tests/bot/ai/test_mode_gates.py` L64-175 (`test_should_enter_hunt_requires_full_fuel_and_full_stock`, `test_should_exit_hunt_when_recovery_takes_priority`) |
| A held mode owns the tick; recovery takes it back | `tests/bot/ai/test_mode_lock.py` L30, L51, L262, L303 |
| Consent by chat or first strike; unconsented never acquired; stand-off never adjacent | `tests/bot/ai/test_human_consent.py` L64-215 |
| One greeting per id, viewport only, collect-owned arrival greets, never displaces a secondary | `tests/bot/ai/test_greeting.py` L94-372 |
| A full human fight: break, partial restock, re-engage, kill | `tests/scenarios/test_human_fight_loop.py` L83, L113 |
| Plan round-trip, completes-here, sanctioned release | `tests/bot/ai/test_intent.py` L74-174 |
| Nearest stale block, expiring coverage and tombstones, sight-stamped window | `tests/bot/ai/test_forage_frontier.py` L73-247 |

**Unverified:** that every test above passes at `ddc13599`. They were read, not run, for this
page.

## 8. Every module

`ai/` is `bot/ai/`. Status: **shipped** means imported by the live decision path at the pin.
**Read** says how deeply each module was read for this page: **full** means its source as cited
above, **doc** means its docstring and signatures only.

| Module | Role (from its source) | Status | Read | Transfers? |
| --- | --- | --- | --- | --- |
| `bot/ai_strategy.py` | the one durable owner per tick; wind-down, gatherer, hysteresis, manual pin | shipped | full | yes: the owner contract (§ 1) |
| `bot/tick_loop.py` | session loop, exit boundary, interrupt flag, scorecard | shipped | doc | partly: one exception boundary; no session end |
| `bot/tick_body.py` | one sync, gate, decide, claim, execute, commit pass | shipped | full | yes: the tick order (§ 2) |
| `bot/tick_loop_actions.py` | in-flight waits and per-kind stall budgets | shipped | full | yes: stall budgets |
| `bot/executor.py` | equipment toggling, belief-refuted command suppression, dispatch, ledger | shipped | full | partly: refuse a performance the model proves impossible |
| `bot/completions.py` | completion on authoritative server signals | shipped | doc | yes: evidence-checked completion |
| `bot/control.py` | operator verbs by file at the tick boundary | shipped | doc | yes: test override |
| `bot/tick_claims.py` | fleet claim file before a collect dispatches | shipped | doc | no: one fairy |
| `ai/__init__.py` | package; names `ai_strategy.decide` as the live planner | shipped | doc | no |
| `ai/block_harvest.py` | scope-shift framing and walk legs over known stock | shipped | doc | no: game mechanic |
| `ai/collect_common.py` | `COLLECT_SCORE`, hop-decline telemetry; records the blacklist deletion | shipped | full | lesson only: no memory without a writer |
| `ai/collect_hops.py` | larder hops and the marooned hop | shipped | doc | no |
| `ai/collect_locks.py` | continue or release a held resource lock; enumerated releases | shipped | doc | yes: enumerated release reasons |
| `ai/collect_mode_outcomes.py` | exhausted, under-fire escape, desync rescan, scan on landing | shipped | doc | partly: named terminal outcomes |
| `ai/collect_mode.py` | the COLLECT arbiter and its gates | shipped | doc | yes: in-mode cascade shape |
| `ai/collect_pickups.py` | in-viewport pickups and the mine-clearance shot | shipped | doc | no |
| `ai/combat_break.py` | leave a losing fight on a projection, not a threshold | shipped | full (docstring L1-30) | yes: project the outcome, not a static floor |
| `ai/combat_close.py` | teleport to target and close the last tiles | shipped | doc | no |
| `ai/combat_landing.py` | landing helpers for enemy-directed teleports | shipped | doc | no |
| `ai/combat_opportunity.py` | single-shot diverts without changing the main lock | shipped | doc | partly: a divert never changes the held goal |
| `ai/combat_prep.py` | weapon check, refuel, target refresh | shipped | doc | no |
| `ai/combat_strategy.py` | the fire decision chokepoint | shipped | doc | no |
| `ai/combat_target.py` | target selection, locking, blocklist | shipped | doc | no |
| `ai/context.py` | `DecideCtx`, the per-decision input bundle; `make_decision` | shipped | full (L215-260) | yes: one immutable decision context |
| `ai/equipment.py` | container predicates | shipped | doc | no |
| `ai/equipment_search.py` | find the best fuel, equipment or deposit target | shipped | doc | no |
| `ai/escape_policy.py` | held retreat obligation; escape priced against exposure | shipped | full | yes (§ 4) |
| `ai/ferry_landing.py` | ferry boarding as a landing | shipped | doc | no |
| `ai/ferry.py` | ferry-aware terrain composition | shipped | doc | no |
| `ai/forage_frontier.py` | staleness-seeking hop; composition prior from fractions | shipped | full | yes (§ 4) |
| `ai/forage.py` | sweep the viewport tile by tile | shipped | doc | partly: finish looking before moving on |
| `ai/greeting.py` | one HELLO per id on arrival, as an overlay | shipped | full | yes, inverted (§ 3) |
| `ai/humans.py` | human classification, priority tiers, rank protection | shipped | full | partly: tiers of who matters |
| `ai/hunt_acquire.py` | resume or acquire; the stand-off greeting visit | shipped | full (L295-335) | yes: approach to be seen, not to act |
| `ai/hunt_lock.py` | held-lock pursuit, resume, break escape | shipped | doc | partly: resume after interruption |
| `ai/hunt_mode.py` | HUNT phase routing behind the break latch | shipped | doc | partly: one latch checked before every phase |
| `ai/hunt_relay.py` | dot-relay travel toward far enemies | shipped | doc | no |
| `ai/intent.py` | committed collect plan with validity, completion and release | shipped | full | yes (§ 4) |
| `ai/larder.py` | argmax fuel scorer over remembered stock | shipped | full (L1-10, L359) | yes: value over cost, re-run each tick |
| `ai/maroon_walk.py` | walk-and-pan last resort before running out of fuel | shipped | doc | partly: a free fallback when costly options fail |
| `ai/mine_clearance.py` | one free shot opens mined access | shipped | doc | no |
| `ai/mine_pin.py` | salt an adjacent enemy's ring | shipped | doc | no |
| `ai/mode_controller.py` | set, clear, hold and apply a mode; manual pin; substates | shipped | full | yes: the owner contract |
| `ai/mode_gates.py` | enter and exit predicates for both modes | shipped | full | yes: hysteresis |
| `ai/movement_exploration.py` | rank exploration targets by fresh reveal | shipped | full (L121-142) | yes: prefer unseen |
| `ai/movement.py` | walk-or-teleport move construction | shipped | doc | partly: one owner of "how do I get there" |
| `ai/pathfinding.py` | terrain-aware paths, Manhattan heuristic | shipped | doc | yes: grid pathfinding in her world |
| `ai/quad_sweep.py` | four-shift, four-radar stationary recon | shipped | doc | no |
| `ai/radar_economics.py` | when a scan is worth its cost | shipped | doc | partly: one price list for attention |
| `ai/reachability.py` | can this command execute now; can a teleport arrive | shipped | doc | yes: preconditions before dispatch |
| `ai/resource_search.py` | hop to the nearest clean fuel dot | shipped | doc | no |
| `ai/scope_scout.py` | free viewport pan before a ferry boarding | shipped | doc | partly: look before committing |
| `ai/scoring_types.py` | behaviour modes, reason kinds, the score record | shipped | full | yes: the reason vocabulary (§ 1) |
| `ai/tactics.py` | HUNT readiness floors and desired equipment; its docstring's radar and map timing is not in it (§ 1) | shipped | full | no |
| `ai/threat_acquisition.py` | choose a new target with named rejection reasons | shipped | full (L114-115) | yes: named rejection reasons |
| `ai/threat_primitives.py` | freshness, enemy predicate, consent gate, sort | shipped | full | yes (§ 3) |
| `ai/threats.py` | per-tick threat scan and pursuit | shipped | doc | partly: freshness windows on percepts |
| `ai/types_codecs.py` | encode and decode for every AI TypedDict | shipped | doc | yes: every state record round-trips |
| `ai/types.py` | session state, config, what survives a respawn | shipped | full (L385-441) | yes (§ 3) |
| `ai/world_types.py` | derived views: threats and path steps | shipped | doc | yes: what she sees kept apart from what she remembers |

Every `ai/` module is imported by at least one other module under `src/` (checked by grep at the
pin: 0 of 51 non-package modules are imported by none).

**Unverified:**
- that each **doc**-read module is reached on the live `decide` path, rather than only imported
  by another module;
- the completions code beyond its docstring and method names.
