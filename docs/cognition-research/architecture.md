# Fairy's cognitive architecture: the choice, the state she keeps, her world and her performances

Board task `88c71d62` (room fairy), under goal `bdc36996` ("Fairy lives her own life, not a
script"). It answers streams 3 and 6 and the typed-interface deliverable of the operator's
2026-11-27 FAIRY brief (ruling `6319bdec`). The task:

- compares the architecture families on the evidence the inventory and the three predecessor
  deep reads gathered, and on `docs/PLAN.md` § Architecture, then recommends one (§ 2 to § 4);
- specifies the state her core keeps, with update rules, bounds and the self-evidence rule (§ 5);
- specifies her world, its persistence and its replay (§ 6);
- specifies the interface from what she intends to what is drawn (§ 7).

**Research only.** No code is written or changed (the operator: "Explicitly flag unverified
assumptions; no coding yet"). Every TypeScript block below is a type sketch for review, not a
module. Nothing in API, osrs-lab or MCPs changes.

**Status words**, the same four `corvis-os.md` uses:

- **implemented**: in code at the pin, no test cited here;
- **tested**: a test at the pin holds it, named by file and line (read, not run, for this page);
- **live-verified**: a dated record of a live run says it worked;
- **proposed**: written down, built nowhere. Everything this page specifies is proposed.

**Unverified** marks a claim not checked against a source, and § 9 collects every one.

## 1. Evidence, pins, and what this page owns

| Source | Pin | What it supplies here |
| --- | --- | --- |
| fairy | origin main `0cd3e8f`; `app/src` is tree `bc6cd813`, the same tree as the inventory's `050df8e3` and `corvis-os.md`'s `68daf8e` (`git rev-parse <commit>:app/src`) | the storybook `Sequence`, `figure.ts`, `turns.ts`, their tests, `docs/PLAN.md`, `docs/animation-research/`. Every `PLAN.md` line number on this page is at `0cd3e8f`, before this task added its pointer and progress row there |
| `inventory.md` (task `4c2b83db`) | fairy `050df8e3`, API `ddc13599`, osrs-lab `4b9df955`, MCPs `d99a3b17` | the three machines in fairy, moonstone's inputs, the first predecessor tables |
| `predecessor-tankpit.md` (task `39e57c0a`) | API `ddc13599` | every Tankpit decision module: durable owner, hysteresis, ranked rungs, greeting, the dwell-bias failure |
| `predecessor-osrs.md` (task `583f4619`) | osrs-lab `8755109c` | the Coordinator, the planner seam, typed absence, bounded recovery, deadlines, replay |
| `predecessor-board.md` (task `14577c5a`) | MCPs `7906c126` | the board's lifecycle and its single-process analogue |
| `corvis-os.md` (MCPs task `9ab5aa38`) | fairy `0cd3e8f` | the same predecessors mapped for the phone; the planner families compared on a phone task; the shared Java core decision |

**One owning description per concern** (ruling `73180031`: one source of truth, lift don't fork).
This page and `corvis-os.md` read the same predecessors, so each concern is described once and
the other page points at it:

| Concern | Owned by | This page |
| --- | --- | --- |
| The six layers across Tankpit, osrs-lab, fairy and the phone; drift since the deep reads | `corvis-os.md` § 1, § 2 | cites its rows; does not restate them |
| The interfaces re-read for reuse (Capability, Catalog, Observation, Proposal, Intent, Coordinator checks, planner seam, bounded recovery) | `corvis-os.md` § 3 | names the rows fairy re-expresses as contracts (§ 4.4) |
| The phone task planner and its candidate table | `corvis-os.md` § 4 | says whether fairy's evidence reopens any row (§ 4.6) |
| The shared Java core and what fairy consumes of it | `corvis-os.md` § 5 | decides the open question § 5.3 leaves to this task (§ 4.5) |
| The intent shape every behavioral output takes | `corvis-os.md` § 6.1 | supplies fairy's vocabulary and parameters (§ 7) |
| Fairy's architecture verdict, her state, her world and her performance interface | **this page** | owns them |

## 2. What the architecture has to do

Each requirement is the brief's, and each carries the evidence that says what failing it looks
like.

| # | Requirement | Evidence of the failure it prevents |
| --- | --- | --- |
| R1 | **Durable intent**: an activity is held until its own exit condition, so a fresh reading cannot flip her every frame | Tankpit retired flat per-tick priority planning as "bad at durable intent, clean interruption/resume behavior, multi-step recovery loops" (`predecessor-tankpit.md` § 5); its owner holds a mode until the mode's own exit gate fires, with entry and exit gates apart "so fighting down from cap does not thrash ownership" (§ 1) |
| R2 | **Many motivations traded off**: rest, comfort, curiosity and company compete continuously | Tankpit never built cross-mode utility because two modes, decided by fuel and stock, never needed it (`predecessor-tankpit.md` § 1); PLAN.md L422-424: the brain's "facts are booleans (needs need a scoring layer)" |
| R3 | **Multi-step activities on objects**, with preconditions, effects and completion evidence (fetch the umbrella, go out, put it down) | osrs-lab's skill contract: available, action, complete on an exact observed consequence, lost, with an activity-class deadline (`predecessor-osrs.md` § 4, § 5); Tankpit closes an action only on an authoritative signal (`predecessor-tankpit.md` § 2) |
| R4 | **Interrupt, resume or abandon** an activity, with abandonment recorded | the brain's `halt` and `interrupt` and its refusal to resume from a snapshot (`corvis-os.md` § 4.3); Tankpit's one sanctioned release path that records why (`predecessor-tankpit.md` § 4) |
| R5 | **No repetition loops and no randomness posing as personality**; doing nothing is allowed | the storybook today: a weighted pick that only excludes the previous one (`app/src/storybook/sequence.ts` L22-32; **tested** `app/tests/storybook.test.ts` L40), a one-step memory with no context; the brain's "same failure twice on the same target ends the run" after a Take retried ten times (`predecessor-osrs.md` § 5) |
| R6 | **Her own behavior never becomes evidence of her preferences** (the emoji loop) | Tankpit's equipment atlas: tiles were hot because sessions looked at them, which sent more sessions back; measured flat over 7,635 pickups in 50 runs, replaced by a prior from "fractions, never visit counts" (`predecessor-tankpit.md` § 4) |
| R7 | **Completion decided from evidence**, never from the performer's say-so | Tankpit `completions.py`, osrs-lab's observed effects and the board's program-computed verdict (`corvis-os.md` § 2, "What the table shows") |
| R8 | **Deterministic replay** of a whole simulated day in a test | PLAN.md L280: "Behavior runs headless and deterministic, so a whole simulated day runs in a test"; `Sequence` already takes injected randomness and elapsed time and keeps its timeline across 24 to 120 Hz (**tested** `app/tests/storybook.test.ts` L62); the brain's 25-interval replay corpus (`predecessor-osrs.md` § 6) |
| R9 | **Offline and local**: no decision waits on a network | moonstone has no microphone, camera or sensor and runs no kiosk yet (`inventory.md` § 2); an interpreter is optional (brief stream 5) |
| R10 | **One owner per layer, no redundant frameworks** | the operator: "decide based on evidence, avoid redundant frameworks"; osrs-lab is the only predecessor that separates every layer in code (`corvis-os.md` § 2) |

## 3. The candidates compared

Each candidate is judged against R1 to R10 on the evidence above. The literature behind each
family is board task `e9a10e94`'s hub, open at this writing; where a claim rests on a primary
source it is cited in § Sources, and otherwise it rests on the predecessors' code.

| Candidate | Where it is strong | Where it fails her requirements | Verdict |
| --- | --- | --- | --- |
| **PLAN.md's proposal as written** (L282-283: world clock and needs, goal scoring, a capability-checked planner, a nested state machine that resumes, a reflex arbiter, a clip machine, a renderer) | It already orders the right concerns, and every stage has a predecessor (`inventory.md` § 1.4) | Each stage is a name without a rule. "Goal scoring" says nothing of hysteresis or commitment (R1), "resumes where it left off" reads as restoring remembered state, which the brain refuses and SCXML's history alone cannot justify (R4; `corvis-os.md` § 4.3 step 4), and nothing in it addresses R5 or R6. The clip machine is now route C's player, not cognition's (`docs/animation-research/runtime.md` L60-72) | **Kept as the skeleton and specified** (§ 4.3) |
| **HFSM alone** (Tankpit's durable modes; the brain's `TutorialStages`) | R1 and R4: durable modes with separate entry and exit gates, an outer stage over an inner planner (**tested**, `corvis-os.md` § 2, HFSM row) | R2: a mode per motivation multiplies transitions, the cost Orkin names for goals with embedded FSMs (Orkin 2006 p. 7). Tankpit avoided it only by having two modes | **Kept for life modes only** (asleep, drowsy, awake), where hysteresis is the point |
| **Utility arbitration alone** (score every candidate each tick, take the best) | R2: continuous trade-offs among needs; every score can carry a reason | R1: re-scoring every tick with nothing held is the flat per-tick planning Tankpit retired (`predecessor-tankpit.md` § 5); a score near a tie flips on noise. R5: if ties or "variety" are resolved by random draws, randomness is the personality | **Kept for choosing objectives and methods**, under the HFSM, with commitment and hysteresis (§ 4.2) |
| **HFSM plus utility arbitration** (the operator's named pairing) | R1 from the HFSM, R2 from utility, and both already have predecessor rules: ordered tiers above, ranking only within a tier, a closed reason vocabulary (`predecessor-tankpit.md` § 1, § 6) | Says nothing of multi-step activities (R3) or completion (R7) by itself | **Recommended**, with authored methods for R3 and the event log for history (§ 4) |
| **GOAP** (Orkin 2006: STRIPS-like actions, A* over cost, replanning around recorded failures) | R3 and recovery: a replan finds a new action whose effect meets a precondition (pp. 10-12). Her catalog is small and closed, the regime F.E.A.R. ran in (small Action Sets, a fixed world-state array, pp. 6, 12), so the phone's objection of a catalog growing with every app (`corvis-os.md` § 4.2) does not apply | R5: A* returns the cheapest plan, so the same situation yields the same plan every time; variety then needs random cost noise, which is randomness posing as personality. Personality lives in *how* she does a thing (take the umbrella, or walk out uncovered because she likes rain), and a cost table hides that choice inside numbers no reason code names. R10: it would add a search planner beside the arbiter that already chooses among alternatives | **Rejected** |
| **HTN, declared method refinement** (SHOP2, GTPyhop: methods decompose a task under a precondition, forward in execution order against the current state, alternatives in a stated order) | R3 with authored variety: each way of doing an activity is a method someone wrote, so every plan is reviewable; forward refinement checks every precondition against simulated state as it goes, so the plan is valid by construction against what she believes. R4: re-refinement from the current observation skips satisfied subtasks (`corvis-os.md` § 4.2, HTN row) | Picks methods in a fixed order, which on its own repeats the same method every time (R5) | **Recommended for activities**, with the method chosen by the utility arbiter rather than by list order (§ 4.2) |
| **Behavior trees** (a modular, reactive structure for switching between tasks that generalizes earlier switching structures, Colledanchise and Ögren, arXiv `1709.00084v6` abstract) | Modularity and reactivity: a higher-priority branch preempts | R1: a priority selector re-ticked every frame is the structure Tankpit retired; holding an activity needs memory nodes, which re-create the HFSM inside the tree. R5: a selector's fixed child order repeats; a random selector is randomness posing as personality. R10: it would be a third framework beside the life-mode HFSM and the method library that already cover switching and sequencing | **Rejected** |
| **Blackboard with an event log** (a shared store read and written by many knowledge sources; the board's append-only trail read through cursors, `predecessor-board.md` § 1.3, § 3) | The **event log** half: one append-only typed history with a monotonic sequence, read by each consumer from its own cursor, never re-read or skipped (`events.ts` L1-30 via `predecessor-board.md` § 1.3). It is what memory, relationships, preferences, metrics and replay all need to read | The **blackboard** half: she is one process with one writer, and no independent knowledge sources compete to write shared facts. A shared mutable store would be a second copy of the world model and the stores of § 5, the same objection `corvis-os.md` § 4.2 makes for the phone | **Event log adopted** as the single owner of her history (§ 5.1); **blackboard rejected** |
| **A learned or remote proposer** (the optional interpreter, board task `a47622ac`; a learned affect model, board task `221708d4`) | Open-ended input and, possibly, richer affect | R8 and R9 if it decides; the brief makes it "not personality owner or animation engine" | **Not a decision layer.** An interpreter reply enters as an input event that may propose an objective, which passes the same arbitration and methods (§ 4.5). A learned model must beat this architecture's baseline on `b0440db3`'s metrics first, which is why `221708d4` waits on this task |

## 4. The recommendation

### 4.1 Decision

**A life-mode HFSM with hysteresis gates, over utility arbitration with commitment that chooses
objectives and the method for each, over a small library of authored methods refined forward
against her believed world, executed one intent at a time with completion decided from world
evidence; one append-only event log as the single owner of her history; and a performance
interface that names what she means, leaving how it is drawn to the active player.**

```
inputs (touch, frame time, weather samples, interpreter replies, operator pin)
  │ each appended to the INPUT JOURNAL (replay source, § 6.6)
  ▼
WORLD SIMULATION (clock, daylight, weather, places, objects, her body)      § 6
  │ observation: typed facts with presence or absence, world revision
  ▼
LIFE-MODE HFSM: asleep / drowsy / awake, entry and exit gates apart           § 4.2
  │ gates which objectives may be candidates
  ▼
UTILITY ARBITER: ordered tiers, then scores with reasons; commitment margin   § 4.2
  │ one foreground objective (+ at most one suspended) and its chosen method
  ▼
METHOD REFINEMENT: authored methods, forward against believed state           § 4.2
  │ a plan of world capabilities; each step re-checked on a fresh observation
  ▼
EXECUTION: one intent per step, deadline from dispatch, effect only on the    § 6.4
  performance's effect point, completion on observed world evidence
  │ PerformanceRequest (intent, affect, per-channel asks)                     § 7
  ▼
PLAYER ADAPTER (storybook Sequence first; route C's player later) ──> receipts
  │
EVENT LOG (append-only, typed, one writer) ──> memory, relationships,        § 5
  preferences, recent history, metrics, each from its own cursor
```

### 4.2 How each layer works

**Life modes (HFSM).** Three modes, chosen for hysteresis, not for activities:

| Mode | Enter when | Exit when | Allows as candidates |
| --- | --- | --- | --- |
| `awake` | sleep propensity below `θ_wake` (§ 6.5), or a waking stimulus of intensity above `θ_rouse` | propensity above `θ_drowsy` | every objective |
| `drowsy` | propensity above `θ_drowsy` | propensity above `θ_sleep` and she is at a resting place (→ `asleep`), or below `θ_wake` (→ `awake`) | rest, go to bed, lamp off, cover face, stay with a familiar person; no exploration |
| `asleep` | from `drowsy` as above | propensity below `θ_wake`, or a stimulus above `θ_rouse` (thunder close by, a touch) | none but waking; a reflex acknowledgement wakes her through `drowsy` |

`θ_sleep > θ_drowsy > θ_wake` keeps the gates apart, Tankpit's hysteresis rule
(`predecessor-tankpit.md` § 1). Each mode is a state of the outer machine and the arbiter runs
inside it, the `TutorialStages` layering of an outer stage over an inner planner
(`predecessor-osrs.md` § 2, § 7).

**Arbitration (utility, ordered tiers, commitment).** Each decision point runs, in order:

1. **Mode filter.** Only objectives the current mode allows are candidates.
2. **Reflex overlay.** A sensed touch or a startling event (thunder) is acknowledged by a
   performance layered on the current activity, not by a new objective, as Tankpit's greeting
   rides on whatever either owner decided (`predecessor-tankpit.md` § 3). The current activity
   resumes after it; it never restarts (the storybook's rule, **tested**
   `app/tests/storybook.test.ts` L24).
3. **Commitment.** The foreground objective holds unless its exit condition fires (done, failed,
   abandoned with a reason) or a challenger's score exceeds it by the commitment margin `m`. This
   is Tankpit's held owner (`ai_strategy.py` L266-270 via `predecessor-tankpit.md` § 1) made
   continuous.
4. **Scoring.** Each candidate objective's score is a product of considerations in `[0, 1]`
   (need urgency, opportunity in the current world, fit to her stable traits, novelty), minus a
   habituation term from recent action history (§ 5.9). Every consideration carries a reason
   code from one closed vocabulary, and the decision records the code of its largest factor,
   Tankpit's `ReasonKind` rule (`predecessor-tankpit.md` § 1, § 6).
5. **Methods.** The winning objective's applicable methods are scored the same way, so "stay dry
   outside" can be taking the umbrella or, for a fairy who likes rain and is in a good mood,
   walking out uncovered, each with its reason.
6. **Ties.** An exact tie is broken by a seeded choice stream (§ 6.6), and only a tie: no
   randomness enters a decision that the scores already decide.
7. **Doing nothing.** A `linger` objective (stay, look about, breathe) is always a candidate
   with its own score, so idleness is a decision with a reason rather than a gap.

**Methods (authored, refined forward).** A method is a precondition over believed facts and an
ordered list of capability steps or sub-objectives. Refinement walks the list forward, applying
each step's declared effects to a copy of the believed state and refusing the method when a
precondition fails, SHOP2's forward refinement (`corvis-os.md` § 4.2, HTN row). The result is a
plan valid against what she believes. Before each step runs, its preconditions are checked again
on a fresh observation, and a step whose effect is already observed is skipped: the Coordinator's
ready checks (`corvis-os.md` § 3, "Ready checks in order"), re-expressed as a rule.

**Execution.** One intent per step. The deadline runs from dispatch and progress never renews it
(`corvis-os.md` § 3, "Outcome clock"). A step that fails is offered to re-refinement within
bounds; the same failure on the same target twice abandons the objective with a reason
(`predecessor-osrs.md` § 5). After a bounded number of failed attempts (three, the board's split
threshold, `predecessor-board.md` § 3) the objective is dropped or decomposed, never retried as
is. One foreground objective and at most one suspended one, the board's two-claim analogue
(`predecessor-board.md` § 3). A suspended objective resumes by a fresh refinement from the
current observation, never by restoring a remembered configuration (`corvis-os.md` § 4.3 step 4;
tech-wiki `osrs-scxml-hierarchical-execution` § Application notes).

### 4.3 What changes in PLAN.md's pipeline

| PLAN.md stage (L282-283) | Kept as | Changed by this page |
| --- | --- | --- |
| `world clock + needs` | the world simulation and her body state (§ 6) | needs are derived from body and world state with explicit dynamics, including two-process sleep pressure (§ 6.5) |
| `goal scoring` | the utility arbiter | ordered tiers above it, a commitment margin, a closed reason vocabulary, habituation from recent history, ties only seeded (§ 4.2) |
| `planner (capability-checked)` | method refinement | authored methods, not search; checked forward during refinement and per step on fresh observation; no separate whole-plan validator (§ 4.5) |
| `nested state machine (resumes where it left off)` | the life-mode HFSM plus one suspended objective | "resumes" means re-refined from the current observation, never restored |
| `reflex arbiter` | the reflex overlay (tier 2) | an overlay on the current activity, not an activity; Rabbit's "the arbiter alone decides" (PLAN.md L430-432) is tier ordering here |
| `animation clip machine` | the player adapter | owned by the animation line (`fa076f1f`, route C); cognition reaches it only through § 7's interface |
| `scene renderer` | unchanged | unchanged |
| "Saved memory ... as separate injected modules" (L322-323) | persistence and the stores of § 5 | memory is derived from the event log by explicit update rules; persistence is a snapshot plus the input journal (§ 6.6) |

### 4.4 Which predecessor contracts fairy re-expresses

Fairy runs in a browser page in TypeScript (`corvis-os.md` § 5.1), so these are contracts,
re-expressed with their tests, as `corvis-os.md` § 5.2 decided for fairy:

| Contract | Owning description | Where it lands here |
| --- | --- | --- |
| Capability with requires, adds and removes, in a versioned catalog | `corvis-os.md` § 3, first two rows | world capabilities (§ 6.4) |
| Observation with a revision; typed absence (unknown is never empty) | `corvis-os.md` § 3; `predecessor-osrs.md` § 3 | `WorldObservation` (§ 6.2) |
| Ready checks, outcome clock from dispatch, same failure twice ends it | `corvis-os.md` § 3 | execution (§ 4.2) |
| Planner seam: select, halt, interrupt, complete, recover, answer, unsent, reset | `corvis-os.md` § 3 | the arbiter and refinement implement these verbs; the HFSM is the outer `halt` |
| Durable owner, separate entry and exit gates, ordered tiers, closed reasons | `predecessor-tankpit.md` § 6 | § 4.2 |
| Commit state only when the action was sent | `predecessor-tankpit.md` § 6 | a world effect only at the performance's effect point (§ 6.4) |
| Never restart a performance in progress; queue the request | `corvis-os.md` § 3, last rows | the player adapter (§ 7.3) |
| Append-only trail read by cursor; rulings kept outside summaries | `predecessor-board.md` § 3 | event log (§ 5.1); identity outside consolidation (§ 5.2) |
| One immutable decision context built once per decision, read by every rung, arbitrating nothing (`DecideCtx`, `context.py` L40-49) | `predecessor-tankpit.md` § 1 | each decision point reads one `WorldObservation` (§ 6.2) and one frozen view of the stores of § 5, so the arbiter, the methods and performance choice all see the same revision |
| One active intent per body channel, with a deadline; a separate evaluator decides completion from world state | `predecessor-board.md` § 3 | one `PerformanceRequest` in flight per channel the player declares (§ 7.1); completion predicates read by the arbiter, never by the player (§ 5.7) |

### 4.5 No separate whole-plan validator, and what that settles in `corvis-os.md`

`corvis-os.md` § 5.3 leaves one question to this task: whether fairy needs a whole-plan
validator, since if she does the owner stays the Java core and fairy would consume a JavaScript
build of it (TeaVM, unverified there). **She does not.**

- The Coordinator exists to validate proposals from a source that is not trusted to respect the
  catalog: osrs-lab's record of 22 invalid model plans caught (PLAN.md L416-418), and the phone's
  remote or learned proposer (`corvis-os.md` § 4.2, last row).
- Fairy's plans have one producer, her own forward refinement over her own authored methods,
  which checks every precondition in execution order as it builds the plan. A second pass over
  the same facts with the same rules would be a duplicate validator (ruling `73180031`).
- The one untrusted source she has, the optional interpreter, is given no plans to propose. Its
  reply may name an objective from her objective catalog with its reason and confidence; the
  arbiter scores it like any other candidate and her methods refine it, so an objective with no
  applicable method is refused. This is how "local planner validates" holds for her (brief
  stream 5) without a validator. The packet itself is `a47622ac`'s.

So fairy consumes no JavaScript build of the Java core, and `corvis-os.md` § 5.3's TeaVM
paragraph and its § 7 item on TeaVM no longer apply to her. That page is the MCPs task
`9ab5aa38`'s to amend; this task's thread tells that task's worker.

### 4.6 Does fairy's evidence reopen any row of `corvis-os.md` § 4.2

`corvis-os.md` § 4.5 asks whether this comparison found a property its table missed. Row by row:

- **GOAP.** Fairy's catalog is small and closed, F.E.A.R.'s regime, which weakens the phone's
  objection for her but not for the phone, whose catalog grows with every app. GOAP is rejected
  here on different grounds (cheapest-plan repetition and costs as hidden personality, § 3).
  The phone row stands.
- **Behavior trees.** Nothing read here supplies whole-plan validation for a tree. The row stands.
- **Blackboard with an event log.** Both pages reject the blackboard as a second store of facts;
  this page adopts the log because fairy has no executor receipts to serve as one. The phone's
  log is its executor's receipts, so the two decisions agree.
- **Utility arbitration.** The phone row says it belongs to the objective layer if objectives
  compete; fairy's objectives always compete, which is why it is central here. The row stands.

## 5. The state her core keeps

Every store below has an owner (one writer), an update rule and a bound. All are **proposed**.
The core is domain-independent: the stores are generic over a domain's ids, and fairy's domain
(her traits, needs, objectives, catalog and methods) is one module plugged into them, as the
brief asks ("Keep core domain-independent and embodiment/platform adapters separate").

### 5.1 Provenance and the event log

```ts
/** Where a record came from. The kind decides what it may be used as evidence for (§ 5.10). */
type Provenance =
  | { readonly kind: "sensed"; readonly sensor: "touch"; readonly inputSeq: number }
  | { readonly kind: "world"; readonly worldRevision: number }
  | {
      readonly kind: "interpreted";
      readonly requestId: string;
      readonly epoch: string;
      readonly decidedOnRevision: number;
      readonly confidence: number;
    }
  | { readonly kind: "self-decision"; readonly decisionSeq: number }
  | { readonly kind: "self-performance"; readonly requestSeq: number }
  | { readonly kind: "consolidated"; readonly fromSeq: number; readonly toSeq: number; readonly count: number }
  | { readonly kind: "authored"; readonly release: string };

interface LogEvent<K extends string, P> {
  readonly seq: number;          // monotonic, assigned by the one writer
  readonly worldMs: number;      // world time (§ 6.1)
  readonly worldRevision: number;
  readonly kind: K;
  readonly provenance: Provenance;
  readonly payload: P;
}
```

- **Update rule.** Append only, by one writer, in world-time order; never edited or deleted in
  place. Consolidation writes a new `consolidated` row and retires the rows it summarizes from
  the working store (§ 5.4).
- **Bound.** The working log holds at most 4,096 rows; persistence keeps the snapshot plus the
  input journal since it, not the whole history (§ 6.6).
- **Readers.** Memory consolidation, the relationship and preference updaters, recent history
  and metrics each read from their own cursor `(seq)`, the board's keyset rule
  (`predecessor-board.md` § 1.3).

### 5.2 Stable identity and personality

```ts
interface Identity {
  readonly release: string;              // changes only with an authored release
  readonly name: string | null;          // open decision 1 in PLAN.md L517
  readonly traits: {
    readonly curiosity: number;          // each in [0, 1]
    readonly sociability: number;
    readonly caution: number;
    readonly playfulness: number;
    readonly orderliness: number;
    readonly rainAffinity: number;       // how rain on her skin and the sound of rain feel to her
    readonly lightSensitivityAtNight: number;
  };
  readonly affectBaseline: { readonly valence: number; readonly arousal: number };
  readonly chronotype: { readonly circadianPhaseMinutes: number };  // § 6.5
}
```

- **Update rule.** None at runtime. A new release replaces it, logged with `authored`
  provenance. Nothing she does or senses changes a trait.
- **Bound.** Fixed fields, each in `[0, 1]` or a declared range.
- **Why.** Identity kept as records outside any summary is the board's rule that rulings come
  first because they are "what a summary is measured to lose" (`predecessor-board.md` § 3).

### 5.3 Temporary affect

```ts
type EmotionKind =
  | "joy" | "contentment" | "curiosity" | "surprise" | "fear" | "sadness"
  | "frustration" | "affection" | "boredom" | "embarrassment";

interface Affect {
  readonly valence: number;                                   // [-1, 1]
  readonly arousal: number;                                   // [0, 1]
  readonly emotions: Readonly<Record<EmotionKind, number>>;   // intensity [0, 1]
  readonly updatedAtWorldMs: number;
}

interface AppraisalImpulse {
  readonly emotion: EmotionKind;
  readonly delta: number;        // |delta| <= 0.5
  readonly causeSeq: number;     // the log event appraised
}
```

- **Update rule.** Each non-self event is appraised into impulses by authored appraisal rules that
  read the event, her traits and her body state. Between events each intensity decays toward zero
  with a half-life per emotion (surprise fastest, contentment slowest), and valence and arousal
  decay toward `Identity.affectBaseline`. Then `intensity = clamp(decayed + delta, 0, 1)`.
- **Bound.** Every value clamped; one impulse per cause event; identical percepts inside a
  refractory window are deduplicated before appraisal (§ 5.4), so a repeated stimulus cannot
  stack.
- **Not evidence.** Her own decisions and performances are never appraised (§ 5.10). Which
  appraisal theory the rules follow is the literature hub's (`e9a10e94`); the learned alternative
  is `221708d4`'s.

### 5.4 Episodic events with provenance, time, salience and decay

```ts
interface Episode {
  readonly seq: number;                 // the log row it came from
  readonly worldMs: number;
  readonly kind: string;                // from the domain's episode catalog
  readonly provenance: Provenance;
  readonly place: string;
  readonly people: readonly string[];   // enrolled ids or "unknown"
  readonly salience: number;            // [0, 1] at encoding
  readonly halfLifeMs: number;          // per episode kind
  readonly count: number;               // > 1 after deduplication
}
```

- **Encoding.** Salience is set once, from appraisal intensity, novelty against recent history,
  and whether a known person was involved.
- **Strength.** `salience · 2^(−(now − worldMs) / halfLifeMs)`, computed on read.
- **Retrieval never rehearses.** Reading an episode does not raise its salience. A memory that
  grows stronger by being recalled is recalled more, the dwell-bias loop
  (`predecessor-tankpit.md` § 4). Only a new external event about the same entity encodes anew.
- **Deduplication.** An identical percept (same kind, source and value) within its refractory
  window increments `count` on the open episode instead of adding one, as the brain's identical
  snapshot does not renew freshness (`predecessor-osrs.md` § 6).
- **Consolidation.** Episodes older than one world-day whose strength is below 0.05 are merged
  per (kind, place, person, day) into one `consolidated` episode carrying the span and count,
  then removed from the working store. Consolidated days older than 90 merge per month.
- **Bound.** At most 4,096 working episodes, one consolidated row per key per day, and per month
  past 90 days.
- **Not reinjected.** Nothing passes her whole history anywhere. A consumer gets a bounded
  retrieval (top `k` by cue match times strength). What the interpreter's packet carries is
  `a47622ac`'s, held to this bound.

### 5.5 Semantic facts

```ts
type FactValue =
  | { readonly kind: "boolean"; readonly value: boolean }
  | { readonly kind: "number"; readonly value: number }
  | { readonly kind: "entity"; readonly value: string };

interface Fact {
  readonly subject: string;              // an object, place or person id
  readonly predicate: string;            // from the domain's predicate catalog
  readonly value: FactValue;
  readonly provenance: Provenance;
  readonly confidence: number;           // 1 for sensed and world observations
  readonly observedAtWorldMs: number;
  readonly expiresAfterMs: number;       // per predicate; then the fact is absent, not false
}

interface PersonClaim {                  // what someone said, kept apart from what she knows
  readonly person: string;
  readonly fact: Fact;                   // provenance "interpreted"
}
```

- **Update rule.** A newer `sensed` or `world` observation of the same `(subject, predicate)`
  replaces the old one. An `interpreted` value never replaces an observed one; it is stored as a
  `PersonClaim`. Where the umbrella is, she knows from having seen it, with `observedAtWorldMs`.
- **Expiry.** Past `expiresAfterMs` the fact reads as absent (typed absence,
  `predecessor-osrs.md` § 3), so a plan built on it is re-checked on observation before its step
  runs (§ 4.2).
- **Bound.** One fact per `(subject, predicate)`, at most 2,048 facts and 512 claims.

### 5.6 Relationships

```ts
interface Relationship {
  readonly person: string;               // enrolled id, or "unknown" for an unattributed touch
  readonly familiarity: number;          // [0, 1]
  readonly warmth: number;               // [-1, 1]
  readonly lastContactWorldMs: number | null;
  readonly recentContactFraction: number; // share of the last 7 world-days with contact
  readonly evidenceWeight: number;       // capped, see below
}
```

- **Update rule.** Only from `sensed` events attributed to that person (present, touched, came
  back) and from `interpreted` events about them with their confidence. Familiarity rises with
  attributed contact and decays slowly with absence; warmth moves by the outcome of contact (a
  touch after she acknowledged them is warm), with step `1 / (evidenceWeight + 1)` and
  `evidenceWeight` capped at 30, so an old relationship can still change. Tankpit's consent and
  greeting books are the precedent: "a book of observed events ... never inferred", and social
  memory outlives a reset of tactical belief (`predecessor-tankpit.md` § 3).
- **Never from herself.** Greeting someone does not make her like them more (§ 5.10).
- **Bound.** At most 16 people; values clamped. Touch on moonstone carries no identity
  (`inventory.md` § 2), so until enrollment exists every touch is `unknown`.
- **Greeting.** How she greets is a function of familiarity, warmth and time since last contact,
  never a per-person flag; Tankpit's once-per-id latch is the canned greeting the brief rules out
  (`predecessor-tankpit.md` § 3).

### 5.7 Objectives

```ts
type ObjectiveStatus =
  | "candidate" | "active" | "suspended" | "waiting" | "awaiting-evidence"
  | "done" | "failed" | "abandoned";

interface Objective {
  readonly id: string;
  readonly kind: string;                 // from the domain's objective catalog
  readonly why: string;                  // reason code from the closed vocabulary
  readonly origin: "need" | "opportunity" | "person" | "interpreted";
  readonly completion: CompletionPredicate;   // over world facts (§ 6.4)
  readonly status: ObjectiveStatus;
  readonly attempts: number;
  readonly maxAttempts: 3;
  readonly waitingOn: CompletionPredicate | null;
  readonly createdAtWorldMs: number;
}
```

- **Legal transitions.** `candidate → active → awaiting-evidence → done`; `active → suspended →
  active`; `active → failed | abandoned` with a reason; `candidate → waiting → candidate` when its
  condition holds. `done`, `failed` and `abandoned` are terminal. This is the board's
  legal-transitions table at one-process scale (`predecessor-board.md` § 3).
- **Update rule.** Only the arbiter changes status. `awaiting-evidence → done` only when the
  completion predicate holds on an observation; the performer never declares it.
- **Bound.** One `active`, at most one `suspended`, at most 8 `candidate` or `waiting`.

### 5.8 Preferences

```ts
interface Preference {
  readonly key: string;                  // an activity, method, object or condition id
  readonly value: number;                // [-1, 1]
  readonly evidenceWeight: number;       // [0, 20]
}

interface OutcomeAppraisal {
  readonly key: string;
  readonly outcome: number;              // [-1, 1]
  readonly needDeltas: Readonly<Record<string, number>>;
  readonly causeSeqs: readonly number[]; // world and sensed events only
}
```

- **Update rule.** `value' = (evidenceWeight · value + outcome) / (evidenceWeight + 1)`,
  `evidenceWeight' = min(evidenceWeight + 1, 20)`. Past the cap this is a moving average with
  step 1/21, so a preference stays revisable.
- **What `outcome` is.** The appraised change in her needs and affect that the world caused
  during and after the activity, computed from world events, her traits and her body state. The
  appraiser never reads the preference it updates, so a preference cannot confirm itself.
- **Bound.** One entry per key in the domain catalog; values clamped.

### 5.9 Recent action history

```ts
interface RecentAction {
  readonly worldMs: number;
  readonly decisionSeq: number;
  readonly objective: string;
  readonly method: string | null;
  readonly performance: string | null;   // the variant performed (§ 7)
  readonly reason: string;
}
```

- **Update rule.** A ring buffer of the last 64 decisions and the last 64 performances, persisted
  with the snapshot so a reload does not reset novelty.
- **Use.** Habituation `h(x) = min(1, Σ 2^(−age / τ_h))` over past occurrences of `x`, read by the
  arbiter (§ 4.2) and by performance choice (§ 7.2). Loop detection: the same objective
  abandoned twice for the same reason inside a window is not offered again inside it.
- **Bound.** 64 plus 64 entries.
- **Never preference evidence.** This store is how often she did something. It makes her less
  likely to repeat herself and is never read by the preference or relationship updaters.

### 5.10 The rule: her own behavior never counts as evidence of a preference

The rule is enforced by type, not by convention. The updaters accept only records whose
provenance cannot be her own:

```ts
type OutcomeProvenance = Extract<Provenance, { readonly kind: "sensed" | "world" }>;

interface PreferenceEvidence {
  readonly appraisal: OutcomeAppraisal;
  readonly provenance: readonly OutcomeProvenance[];  // a self-decision or self-performance cannot be named
}

interface RelationshipEvidence {
  readonly person: string;
  readonly provenance: Extract<Provenance, { readonly kind: "sensed" | "interpreted" }>;
  readonly outcome: number;
}
```

`self-decision` and `self-performance` rows exist in the log, in recent history and in episodic
memory (she remembers what she did), but no constructor of `PreferenceEvidence`,
`RelationshipEvidence` or an `AppraisalImpulse` accepts them. An `interpreted` statement that she
likes something ("you love rain, don't you?") is a `PersonClaim` about what that person believes,
never her preference.

**Worked example: rain, the window, and the loop that does not happen.** World day 3, rain from
20:30. Her `rainAffinity` trait is 0.7. The preference `watch-rain-from-window` starts at value
0.10 with weight 4.

| World time | What happens | Preference value (weight) | Habituation of `watch-rain` |
| --- | --- | --- | --- |
| Day 3, 21:10 | Candidates: watch rain from the window 0.58 (reason `stimulation-low`), read by the lamp 0.41, linger 0.20. She watches. The log gets a `self-decision` row | 0.10 (4): the choice itself changes nothing | 0.00 → 1 occurrence |
| Day 3, 21:30 | The world gave 20 minutes of rain sound and view: stimulation need fell 0.62 → 0.31, she stayed dry (exposure 0), contentment rose. The appraiser reads those `world` events and her traits: outcome +0.40 | (4 · 0.10 + 0.40) / 5 = **0.16** (5) | |
| Day 4, 21:00 | Rain again. She watches again; the view is habituated, so the same rain lowers stimulation less (0.58 → 0.42): outcome +0.25 | (5 · 0.16 + 0.25) / 6 = **0.18** (6) | about 0.5, lowering its score |
| Day 5, 21:00 | Rain again. Habituation lowers the watch score below reading; she reads. No `watch-rain` outcome is appraised | 0.18 (6) | decaying |

The value converges because each update is a measured outcome, and the outcome itself shrinks as
the stimulus habituates. A rule that learned from her choices would add evidence on every watch,
make watching likelier, and add evidence again: the Tankpit atlas's loop, and the emoji loop the
brief names. The same holds for gestures: if she waved four times today, recent history makes a
fifth wave less likely (§ 7.2), and nothing records that she "likes waving".

## 6. Her world

Weather, light and time are inside her world first (the operator: "Weather is primarily INSIDE
Fairy's world; optional sync to real local weather or independently simulate/configure it"). No
real sensor is needed for any of it. All **proposed**.

### 6.1 Clock

```ts
interface WorldClock {
  readonly worldMs: number;              // monotonic world time, integer milliseconds
  readonly revision: number;             // increments on every world change
  readonly dayIndex: number;
  readonly minuteOfDay: number;
  readonly anchor: { readonly wallMs: number; readonly worldMs: number };  // set on load
}
```

World time advances with wall time at rate 1 while the page runs. The simulation steps at a
fixed 100 ms of world time, decoupled from frame rate: frame deltas accumulate and drive whole
steps, as `Sequence.step` keeps its timeline across 24 to 120 Hz (**tested**
`app/tests/storybook.test.ts` L62) and the trial runs fixed substeps (`inventory.md` § 1.2).
A test runs a world-day by stepping without waiting.

### 6.2 What she observes

```ts
type Observed<T> = { readonly present: true; readonly value: T } | { readonly present: false };

interface WorldObservation {
  readonly revision: number;
  readonly worldMs: number;
  readonly place: string;
  readonly daylight: Daylight;
  readonly weather: Observed<WeatherState>;        // absent indoors without a window
  readonly visibleObjects: readonly ObjectView[];  // in her place and seen through windows
  readonly body: BodyState;
}
```

The simulation is the ground truth; she observes her place and what its windows show. An object
elsewhere is known only as a remembered fact (§ 5.5), so "the umbrella was not where she left it"
is a failed precondition on observation and a re-refinement, not omniscience.

### 6.3 Daylight and weather

```ts
interface Daylight {
  readonly sunElevationDeg: number;
  readonly ambient: number;              // [0, 1]
  readonly phase: "night" | "dawn" | "day" | "dusk";
}

type WeatherKind = "clear" | "cloudy" | "fog" | "drizzle" | "rain" | "storm";

type WeatherSource =
  | { readonly mode: "simulated"; readonly seedStream: "weather" }
  | { readonly mode: "configured"; readonly scheduleId: string }
  | { readonly mode: "synced"; readonly lastSampleSeq: number; readonly lastSampleWallMs: number };

interface WeatherState {
  readonly kind: WeatherKind;
  readonly intensity: number;            // [0, 1]
  readonly wind: number;                 // [0, 1]
  readonly source: WeatherSource;
}
```

- **Daylight.** Sun elevation from world day and minute at a configured latitude (simulated), or
  from the real date at a configured location (synced; the location is configuration, never
  sensed). The solar formula is a standard astronomical calculation; which one is an
  implementation choice (**unverified** here). Light in a place is daylight times the place's
  window factor plus its lit lamps.
- **Weather, simulated.** A Markov chain over `WeatherKind` stepped per world-hour with seasonal
  transition tables, drawn from a counter-based stream keyed by `(worldSeed, "weather", hourIndex)`
  (§ 6.6), so any hour is computable from the seed. Thunder within a storm hour is drawn from the
  same stream.
- **Weather, configured.** A fixed schedule for tests and demonstrations.
- **Weather, synced.** One path, not two: the simulation always runs, and a sample from a real
  weather source is an input (journaled, § 6.6) that sets the state at its time; between samples
  the chain continues from the last assimilated state, and a sample older than its freshness
  window is logged `weather.sync-stale`. Which source, and whether moonstone may call it, is
  **unverified** and an operator decision.
- **Consequences, not animations.** Rain on an exposed place raises wetness at
  `exposure × intensity`; wetness lowers comfort, scaled by her traits; thunder is a startle
  impulse scaled by `caution`; fog lowers what windows show. Performance then follows from body
  state and affect (§ 7), never from a weather-to-animation table.

### 6.4 Places, shelter, objects and capabilities

```ts
interface Place {
  readonly id: string;                   // e.g. "window-seat", "porch", "garden", "bed"
  readonly indoor: boolean;
  readonly exposure: number;             // 0 fully sheltered .. 1 open sky
  readonly windowFactor: number;         // share of daylight that reaches it
  readonly viewsOf: readonly string[];   // places its windows show
  readonly links: readonly { readonly to: string; readonly travelMs: number }[];
}

interface WorldObject {
  readonly id: string;
  readonly kind: string;                 // "umbrella", "lamp", "book", "bed", ...
  readonly at: { readonly place: string } | { readonly heldBy: "fairy" };
  readonly state: Readonly<Record<string, boolean | number>>;  // per-kind schema, decoded strictly
}

interface CompletionPredicate {          // world facts that must hold on an observation
  readonly all: readonly { readonly subject: string; readonly predicate: string; readonly value: FactValue }[];
}

interface WorldCapability {
  readonly name: string;                 // "umbrella.take", "lamp.switch-off", "bed.lie-down"
  readonly objectKind: string;
  readonly requires: CompletionPredicate;
  readonly adds: CompletionPredicate;
  readonly removes: CompletionPredicate;
  readonly performance: { readonly intent: SemanticIntent; readonly effectPoint: "start" | "marker" | "end" };
  readonly activityClass: "brief" | "walk" | "settle" | "long";  // its outcome deadline
  readonly completion: CompletionPredicate;  // evidence: what must be observed after
  readonly lost: CompletionPredicate | null; // an outcome ruled out after dispatch
}

interface WorldCatalog {
  readonly version: number;              // moves when any capability's facts or deadline change
  readonly capabilities: readonly WorldCapability[];
}
```

- **The record shape** is the lifted `Capability(name, requires, adds, removes)` in a versioned
  catalog (`corvis-os.md` § 3), with osrs-lab's skill parts beside it: an activity-class deadline,
  completion on an exact observed consequence, and a lost predicate (`predecessor-osrs.md` § 4).
- **Shelter** is a place's `exposure`, or an object's: an open umbrella held by her sets her
  effective exposure to 0.2.
- **The effect lands with the performance.** A capability's `adds` and `removes` apply when its
  performance reaches its effect point (the hand closes on the umbrella), as Tankpit commits
  state only when the command was sent (`predecessor-tankpit.md` § 2). An interrupted
  performance before that point changes nothing.
- **Completion is observed.** The step completes when its `completion` predicate holds on a later
  observation, never when the animation ends.
- **The player gates the catalog.** A capability is available only if the active player adapter
  can perform its intent (§ 7.1). With the storybook, `umbrella.take` is unavailable, so she does
  not take an umbrella she cannot be seen taking; the world grows as her repertoire does.
- **Starting set**, to expand gradually as the brief says: places `window-seat`, `room`, `bed`,
  `porch`, `garden`, the mushroom seat of the current scene; objects `lamp`, `bed`, `book`,
  `umbrella`, `window`.

### 6.5 Her body: needs and circadian sleep pressure

```ts
interface BodyState {
  readonly place: string;
  readonly posture: "seated" | "standing" | "lying";
  readonly wetness: number;              // [0, 1]
  readonly warmth: number;               // [0, 1]
  readonly sleepPressure: number;        // S in [0, 1]
  readonly needs: {
    readonly rest: number;               // from S and C
    readonly comfort: number;            // from wetness, warmth and light at night
    readonly stimulation: number;        // rises in unchanging surroundings, habituates
    readonly company: number;            // rises with time since a familiar contact
  };
}
```

- **Two-process sleep pressure** (Borbély et al. 2016 is the reappraisal of the model). A
  homeostatic pressure `S` rises toward 1 while awake, `dS/dt = (1 − S) / τ_wake`, and falls while
  asleep, `dS/dt = −S / τ_sleep`. A circadian term `C(t) = A · cos(2π (t − φ) / 24 h)`, with `φ`
  from `Identity.chronotype`. Sleep propensity is `S − C`, which the life-mode gates of § 4.2
  read. The constants are tuned for her, not taken from physiology (**unverified** as a model of
  anything but her).
- **Lights on late.** Light in her place above a bedtime threshold adds to the waking drive, so
  with a lamp on at 23:30 her propensity sits between `θ_drowsy` and `θ_sleep`: she is drowsy and
  cannot settle, and the arbiter's candidates are switch the lamp off (if the catalog allows it),
  cover her face, yawn, or stay up with a familiar person who is present.
- **Needs** are derived each step from body and world state; they are bounded `[0, 1]` and feed
  the arbiter's urgency considerations.

### 6.6 Save, reload, time passing while closed, and deterministic replay

```ts
interface Snapshot {
  readonly schema: "fairy-world-1";      // decoded strictly; any other value is refused
  readonly codeRelease: string;
  readonly worldSeed: string;
  readonly streams: Readonly<Record<RandomStream, number>>;  // counters
  readonly clock: WorldClock;
  readonly world: { readonly places: readonly Place[]; readonly objects: readonly WorldObject[]; readonly weather: WeatherState };
  readonly body: BodyState;
  readonly mind: {
    readonly identity: Identity;
    readonly affect: Affect;
    readonly episodes: readonly Episode[];
    readonly facts: readonly Fact[];
    readonly claims: readonly PersonClaim[];
    readonly relationships: readonly Relationship[];
    readonly objectives: readonly Objective[];
    readonly preferences: readonly Preference[];
    readonly recent: readonly RecentAction[];
    readonly lifeMode: "awake" | "drowsy" | "asleep";
  };
  readonly logCursorSeq: number;
  readonly savedAtWallMs: number;
}

type RandomStream = "weather" | "thunder" | "ties" | "performance-variant";

type JournalInput =
  | { readonly kind: "frame"; readonly deltaMs: number }
  | { readonly kind: "touch"; readonly x: number; readonly y: number }
  | { readonly kind: "weather-sample"; readonly state: WeatherState; readonly sampledAtWallMs: number }
  | { readonly kind: "interpreter-reply"; readonly requestId: string; readonly epoch: string; readonly body: string }
  | { readonly kind: "performance-receipt"; readonly receipt: PerformanceReceipt }
  | { readonly kind: "operator-pin"; readonly objective: string | null };

interface JournalEntry {
  readonly inputSeq: number;
  readonly wallMs: number;
  readonly input: JournalInput;
}
```

- **Save.** A snapshot on a world-time interval and when the page is hidden, plus every input
  appended to the journal as it arrives. Each record type has one encoder and one strict decoder
  that refuses a missing or extra field, the brain's `ViewDecode` rule (`predecessor-osrs.md`
  § 6). A schema change ships with one tested, one-way migration that rewrites a saved snapshot
  to the new schema once; no reader accepts two schemas.
- **Reload.** Decode the snapshot, replay the journal since it, then compute the gap
  `wallNow − savedAtWallMs`.
- **Time passing while closed.**
  - A negative gap (the wall clock moved back) advances nothing; the anchor is reset and
    `clock.reversed` is logged.
  - Up to a catch-up horizon of 72 world-hours, the world is stepped forward at a coarse 60 s
    step with her **offstage**: the same HFSM, arbiter and methods decide, performances are not
    requested, and capabilities apply at their effect points as their activity-class durations
    elapse. She sleeps when her propensity says so and shelters when it rains.
  - Offstage episodes are consolidated as they are made, at most 8 per world-day ("slept 22:40
    to 07:10", "rain most of the afternoon"), so a closed weekend does not flood memory.
  - Past the horizon, the world is set analytically for the current time (daylight from the
    clock, weather from its stream for the current hour, `S` from its closed form for a normal
    day), and one `absence.long` episode records the span. Relationship recency decays from its
    timestamps without extra steps.
- **Deterministic replay.** Given the snapshot, the journal and the code release, replay
  reproduces the event log row for row. What makes it so:
  - every random draw comes from a counter-based stream keyed by `(worldSeed, stream, counter)`,
    one stream per consumer, so a new consumer never shifts another's draws;
  - world time comes only from journaled frame deltas;
  - every external answer (weather sample, interpreter reply, performance receipt) is journaled
    and replayed, never re-fetched.
  A replay test compares the hash of the replayed log with the recorded one; seeded scenarios and
  their metrics are board task `b0440db3`'s.
- **Interruption.** A touch is a journaled input like any other: the reflex overlay acknowledges
  it and the foreground objective continues, or, if the person's presence wins arbitration,
  becomes the suspended objective and resumes by re-refinement (§ 4.2).

**Worked case: a thunderstorm, the umbrella, a late lamp.** With a player that can perform it
(route C or later): day 6, 16:00, she is reading on the porch (exposure 0.6) and a storm begins.
Wetness rises, comfort falls and the first thunder is a fear impulse scaled by her caution. Her
read objective's exit gate fires on comfort; the candidates are shelter indoors, take the
umbrella and go to the garden (her stimulation is low), or stay. She goes in; the method's steps
are checked on fresh observations and complete on `fairy.at = room`. At 23:30 the lamp is on and
her sleep propensity is high; she is drowsy, cannot settle, and switches the lamp off, then sleeps
until the next thunder close by rouses her through `drowsy`. With the storybook player, the same
world runs, but she cannot leave her seat: she shelters by staying under the mushroom cap (the
scene's covered place), watches the storm, startles at thunder within the head turns and
eyelids the storybook has, and dozes.

## 7. From intent to performance

The performance side is an interface any animation route can satisfy, so that what route C
(board task `b80db936`) or a later route can draw does not change cognition. It follows the
asset contract's constraints as Fairy2 (the animation session) stated them (post `3fde8cf2` on
`8375dc02`): the player answers view ids, per-view expression patches, a gaze target and body
motion on its single body machine; breath, blink and the hair, skirt and wing springs are its own
channels with their own clocks; a head turn ends on an approved view painting, so a request names
a target view and never an angle; cognition never requests secondary motion. All **proposed**.

Fairy2 answered this task's consultation (post on this task's thread at 2026-11-28T01:02Z) with
three further rules, folded in below: the view sign convention is not yet fixed by the contract
(§ 7.1); a route C gesture is a whole-figure painted clip that owns the face and gaze while it
plays, so an expression or gaze ask during it is refused or queued with a typed reason, never
layered on top; and a body moment's vocabulary entry declares its starting view, its ending view,
its duration and the keys at which it may be interrupted, since mid-segment frames have no
reverse path.

### 7.1 The types

**View sign convention.** `asset-contract.md` § 3 names left and right views with ± yaw but does
not state which way is which. This page uses: **left and right name the side of the screen her
face points toward, as the viewer sees it.** Under that convention the storybook's away head
(frame 0, a profile looking out at the rain toward screen left) is `profile-left` and its held
head (frame 6, the expressions.png master, three-quarter toward the viewer with the face angled to
screen left) is `three-quarter-left`. Both readings are Fairy2's, judged by eye from the
paintings, not measured, and the convention itself is owed to the asset contract
(**unverified**, § 9).

```ts
type ViewId =                            // docs/animation-research/asset-contract.md § 3
  | "front" | "three-quarter-left" | "three-quarter-right"
  | "profile-left" | "profile-right" | "back";

type PlayerChannel = "body" | "view" | "face" | "gaze";

type SemanticIntent =
  | { readonly kind: "acknowledge"; readonly toward: string }      // a person or "screen"
  | { readonly kind: "attend"; readonly target: string }           // an object, place or weather
  | { readonly kind: "rest" }
  | { readonly kind: "sleep" }
  | { readonly kind: "wake" }
  | { readonly kind: "yawn" }
  | { readonly kind: "think" }
  | { readonly kind: "startle"; readonly cause: string }
  | { readonly kind: "decline-unknown"; readonly about: string }   // cannot see, cannot tell
  | { readonly kind: "perform-capability"; readonly capability: string }
  | { readonly kind: "linger" };

interface AffectSnapshot {               // read by the player's own channels; never a command
  readonly valence: number;
  readonly arousal: number;
  readonly dominant: EmotionKind | null;
  readonly intensity: number;
  readonly drowsiness: number;           // [0, 1], e.g. for the blink channel's rate and lid weight
}

interface PerformanceRequest {
  readonly epoch: string;                // corvis-os.md § 6.1: the intent's identity
  readonly sequence: number;             // never reset within an epoch
  readonly decidedOnRevision: number;    // the world revision it was decided on
  readonly vocabularyVersion: number;    // refused if the player's vocabulary has moved
  readonly intent: SemanticIntent;
  readonly affect: AffectSnapshot;
  readonly asks: {
    readonly body: string | null;        // a moment id from the declared vocabulary
    readonly view: ViewId | null;        // a target view, never an angle
    readonly expression: { readonly eyes: string | null; readonly brows: string | null; readonly mouth: string | null };
    readonly gaze: string | null;        // a target id the player resolves to a point
  };
  readonly durationClass: "brief" | "hold" | "long";
}

interface BodyMoment {
  readonly id: string;                   // what a request names, e.g. "yawn"
  readonly source: string | null;        // provenance only, e.g. "animations/seated-yawn/animation.json"
  readonly fromViews: readonly ViewId[]; // the views it may start from
  readonly endsOnView: ViewId;           // the approved painting it ends on, byte for byte
  readonly durationMs: number;
  readonly interruptibleAt: readonly string[];  // named keys; between keys it plays on
  readonly owns: readonly PlayerChannel[];      // channels it holds while it plays
  readonly effectMarker: string | null;  // the key a world capability's effect lands on
}

interface PlayerVocabulary {             // declared by the adapter before any request
  readonly version: number;
  readonly bodyMoments: readonly BodyMoment[];
  readonly views: readonly ViewId[];
  readonly expressions: readonly { readonly view: ViewId; readonly eyes: readonly string[]; readonly brows: readonly string[]; readonly mouth: readonly string[] }[];
  readonly gazeTargets: readonly string[];
}

type PerformanceReceipt =
  | { readonly kind: "started"; readonly sequence: number; readonly atWallMs: number }
  | { readonly kind: "effect-point"; readonly sequence: number; readonly atWallMs: number }
  | { readonly kind: "completed"; readonly sequence: number; readonly atWallMs: number; readonly performed: PerformanceRequest["asks"] }
  | { readonly kind: "interrupted"; readonly sequence: number; readonly atWallMs: number; readonly beforeEffectPoint: boolean }
  | {
      readonly kind: "refused";
      readonly sequence: number;
      readonly code:
        | "PERFORMANCE_UNAVAILABLE"        // nothing declared realizes it
        | "PERFORMANCE_STALE_VOCABULARY"   // decided on an older vocabulary version
        | "PERFORMANCE_VIEW_UNREACHABLE"   // the body moment cannot start from the current view
        | "PERFORMANCE_CHANNEL_OWNED"      // a playing moment owns that channel (face, gaze)
        | "PERFORMANCE_BUSY_QUEUED";       // queued until the next interruptible key or the end
    };
```

**Interruption rules the player enforces.** A performance in progress is never restarted. A new
request that needs a channel a playing body moment `owns` is refused `PERFORMANCE_CHANNEL_OWNED`
if it is only an expression or gaze ask, and queued `PERFORMANCE_BUSY_QUEUED` if it needs the body,
taking effect at the moment's next `interruptibleAt` key. So a touch during a yawn is acknowledged
at the yawn's next key, not on top of it. The reflex overlay of § 4.2 obeys the same rule.

The request carries the identity fields of `corvis-os.md` § 6.1's intent shape (epoch, a
sequence never reset, the revision it was decided on) and names an id from her own versioned
vocabulary. It is not a world capability: an expressive performance changes no world fact, and
the capability shape refuses a step that changes nothing (`BRAIN_UNOBSERVABLE_STEP`,
`corvis-os.md` § 3). A world capability names the intent its performance carries
(`perform-capability`, § 6.4).

### 7.2 How a performance is chosen: composed, not looked up, not random

For each intent, cognition (not the player) chooses the per-channel asks:

1. **Candidates** are the combinations the vocabulary declares that can realize the intent, from
   an authored fitness table of intent and affect to body moments, views, expressions and gaze.
   The table rates fit; it does not name one answer.
2. **Feasibility.** A combination is dropped if its expression patch is not declared for its view,
   or its body moment cannot start from the current view.
3. **Score** = fit to the intent and the current affect, minus the habituation of that variant
   from recent history (§ 5.9).
4. **Ties** are broken by the `performance-variant` stream. Randomness never outvotes fit.
5. **Nothing feasible.** The intent falls to the next intent the arbiter offers (for
   `decline-unknown` with no shrug or head tilt available, `think`), and the miss is logged with
   the refusal code, so metrics can count how often her repertoire limited her.

So the same "acknowledge" after a long absence and after five minutes differs, because affect,
the relationship and habituation differ, not because a dice roll did.

### 7.3 The storybook as the first adapter

The storybook's `Sequence` becomes the first player adapter. Its moments become the declared
vocabulary; `next()` and `choose()` move to cognition; `tap()` becomes a `touch` input to the
journal; its rule that a greeting in progress is never restarted and a tap during a bridge is
queued stays in the adapter (`app/src/storybook/sequence.ts` L64-80; **tested**
`app/tests/storybook.test.ts` L24) and answers `PERFORMANCE_BUSY_QUEUED`.

| Channel | What the storybook can do (source) | Declared as |
| --- | --- | --- |
| Body | one held seated body every frame (`figure.ts` L30-33); breath is a sine at 2.4 s (L29), player-owned | `seated` only; route C's yawn joins when it lands (below) |
| View | the held master head (frame 6) and six turn layers 0 to 5 from the away pose, blended only on the last three steps (`turns.ts` L7-43; `sequence.ts` L50-56) | `profile-left` (frame 0) and `three-quarter-left` (frame 6) under § 7.1's convention, plus the partway look of `watch` (frames 0 to 2, `sequence.ts` L9) as a gaze, not a view, since it ends back on frame 0 |
| Eyes | patches on the held head only, never during a turn: closed (7), half (8), glance toward image right (9) and left (11) (`figure.ts` L20-25, L36-45) | `open`, `half`, `closed`, `glance-right`, `glance-left`, for the held view only |
| Brows, mouth | none: mouth replacement was removed (board task `e14ce613`) | none declared |
| Gaze | toward the rain (away, partway) or toward the viewer (held head), with the two small glances | `rain`, `viewer`, `image-left`, `image-right` |
| Blink | sequenced as the `blink` moment while facing (`sequence.ts` L14, L96-98) | player-owned; the adapter keeps choosing blinks itself, and may read `affect.drowsiness` |

| Intent | Storybook realization | Status |
| --- | --- | --- |
| `acknowledge(screen)` | turn to the held view, `hello` (eyes 6, 8, 7, 8, 6), then `return` (`sequence.ts` L12, L16, L17, L91-95) | performable now |
| `attend(rain)` | `watch`: the partway look and back (L9) | performable now |
| `rest` | turn, then `doze` (L10) | performable now |
| `sleep` | eyes `closed` held on the held view (frame 7); a lying-down pose needs new art | partly: the hold is performable, the posture is not |
| `wake` | `wake` (L11) | performable now |
| `think` | `glance-left`, `glance-right` on the held view (L15) | weak but performable |
| `startle(thunder)` | a quick turn toward the rain or viewer with eyes `open`; no startle drawing exists | weak; a startle key is new art |
| `yawn` | route C's `seated-yawn`, declared as below | refused `PERFORMANCE_UNAVAILABLE` until route C lands it in the runtime |
| `decline-unknown`, shrug, head tilt, wave, walking, holding an umbrella | none | refused `PERFORMANCE_UNAVAILABLE`; each needs new art from the animation route |

**The yawn's vocabulary entry**, as Fairy2 specified it from route C (board task `b80db936`;
`docs/animation-research/route-c.md`):

| Field | Value |
| --- | --- |
| `id` | `yawn` |
| `source` | `animations/seated-yawn/animation.json` |
| `fromViews` | `three-quarter-left` (the held head, frame 6), not the away head and not mid-turn |
| `endsOnView` | `three-quarter-left`, back on the master byte for byte |
| `durationMs` | about 4,400 (1.9 s up, 0.75 s hold, 1.9 s down, at 24 fps) |
| `interruptibleAt` | `rest`, `rise`, `cover`, `peak` |
| `owns` | `body`, `face`, `gaze`: the clip's head, face and arms come from its generated frames |
| Status | an experiment, not in the runtime: the first two-key take failed the operator's review (the hand dissolved and reappeared), and the four-key take awaits his review |

What this means for her life on the storybook today: the world, her state and her decisions run
in full, but the catalog gate (§ 6.4) limits her to seated activities under the mushroom cap.
That is a limit of her drawings, stated rather than hidden, and it lifts one performance at a
time as route C adds moments, with no change to cognition.

## 8. One decision, end to end

```
frame delta (journaled) ─> world steps (100 ms each): clock, daylight, weather, body, needs
  ─> observation (revision r)
  ─> life-mode gates (S − C against θ)            ─ mode change logged with its reason
  ─> receipts since last step: effect points apply world effects; completions checked on r
  ─> if no performance is running or a decision point is due:
       reflex overlay? ─> PerformanceRequest (acknowledge / startle), current objective kept
       arbiter: tiers, commitment margin, scores with reason codes, seeded ties
       method: refine forward on believed facts; ready-check the next step on r
       ─> PerformanceRequest (epoch, sequence, r, intent, affect, asks)
  ─> log rows: decision (self-decision), request (self-performance), percepts (world/sensed)
  ─> updaters read their cursors: affect, episodes, facts, relationships, preferences, recent
```

## 9. Unverified assumptions

- **Every constant on this page** (thresholds `θ`, the commitment margin `m`, half-lives, the
  bounds 4,096, 2,048, 64, 30, 20, 16, 8, the 72-hour horizon, the 60 s catch-up step, exposure
  0.2 under an umbrella, the worked example's numbers) is a starting value for review, not a
  measurement. Board task `b0440db3`'s seeded scenarios tune and test them.
- **That HFSM plus utility with commitment avoids both flicker and obsession** on her needs. The
  rules come from Tankpit, where two modes made the problem easy; with four needs it is a design
  claim until `b0440db3` measures repetition, dithering and stuck objectives over multi-day runs.
- **That authored methods give enough variety** without a search planner. Measured by the same
  replay metrics; if they show repetition the method library grows, which is authored work.
- **The view sign convention and the storybook's view ids.** § 7.1 fixes left and right as the
  side of the screen her face points toward; `asset-contract.md` § 3 does not yet state a
  convention, so it is owed there. The storybook's `profile-left` and `three-quarter-left` are
  Fairy2's readings by eye; the yaw values are unmeasured.
- **The yawn's entry** (§ 7.3) is route C's experiment, awaiting the operator's review; its
  durations and keys may change with the take he approves.
- **Whether the player's blink and breath channels read `affect.drowsiness`.** Proposed here; the
  channel owner is the animation route.
- **IndexedDB persistence in moonstone's kiosk profile.** No kiosk runs on moonstone yet
  (`inventory.md` § 2); whether its browser profile keeps IndexedDB across restarts is unmeasured.
- **The synced weather source** and whether moonstone may reach it: an operator decision, and no
  source was read for this page.
- **The solar elevation formula** and its accuracy at the configured location.
- **The two-process constants**: the model is cited for its structure only; `τ_wake`, `τ_sleep`,
  `A` and `φ` are hers to tune.
- **That the predecessor contracts keep their properties in TypeScript**: each needs its own
  tests in fairy (`inventory.md` § 5).
- **Offstage catch-up cost** on the Pi 4: 72 world-hours at a 60 s step is 4,320 steps; their
  cost on moonstone is unmeasured.
- **The touch path on moonstone's panel** (`inventory.md` § 2, § 5).

## Sources outside the repositories

- Jeff Orkin, "Three States and a Plan: The A.I. of F.E.A.R.", GDC 2006, as read and pinned by
  `corvis-os.md` § Sources (sha256 `72965c88...`); pages cited here: 6, 7, 10 to 12.
- Michele Colledanchise and Petter Ögren, "Behavior Trees in Robotics and AI: An Introduction",
  arXiv `1709.00084v6`, abstract, as read by `corvis-os.md` § Sources.
- Joon Sung Park et al., "Generative Agents: Interactive Simulacra of Human Behavior", arXiv
  `2304.03442v2`, abstract read through `scholarly_arxiv_search` on 2026-11-28. Its architecture
  "store[s] a complete record of the agent's experiences", synthesizes reflections and retrieves
  them to plan; this page keeps a bounded, consolidated store instead (§ 5.4) because the brief
  forbids reinjecting all prior outputs. Its retrieval scoring was not read here (**unverified**).
- Alexander A. Borbély, Serge Daan, Anna Wirz-Justice and Tom Deboer, "The two-process model of
  sleep regulation: a reappraisal", Journal of Sleep Research (2016), DOI `10.1111/jsr.12371`,
  record read through `scholarly_openalex_get_work` on 2026-11-28; cited for the model's two
  processes only.
- tech-wiki at `dc92fdc`: `shop2-htn-planner-forward-state-and-anytime-search`,
  `osrs-gtpyhop-prerequisite-planning`, `osrs-scxml-hierarchical-execution`,
  `osrs-planning-architecture-evidence`, each through `corvis-os.md`'s reading.
- The literature hub for believable agents, appraisal, motivation and habituation is board task
  `e9a10e94`, open at this writing; its findings may refine § 5.3's appraisal rules and § 7.2's
  fitness table, not the architecture choice, which rests on the predecessors' code.
