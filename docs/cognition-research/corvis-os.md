# Corvis OS: the intelligence layer and the phone task planner

MCPs board task `9ab5aa38` (room corvis), the second of six Corvis OS research passes (the
operator calls this one CorvisOS2). It answers clause 2 of the operator's 2026-11-27 Corvis OS
brief (ruling `9ecbf67e`): distinguish the objective, information and state, planning, decision
and policy, HFSM and execution layers across the lineage Tankpit, OSRS lab, fairy and Corvis OS
(ruling `72ea1256`), identify reusable interfaces without duplicating frameworks, and decide
whether a shared runtime or library is justified and in what language. Ruling `73180031` binds
every decision here: no back-compat shims, thin wrappers, fallbacks, legacy code or type aliases;
one source of truth; no duplicate or divergent code; lift, don't fork. Ruling `3df334e8` keeps
privileged execution isolated from model inference. Ruling `16235d76` (2026-11-28) confirmed that
"Ferry" in the brief is this repository.

Research only: nothing is built, and the Pixel 8 was not touched or queried. Nothing in API,
osrs-lab, MCPs or the tech-wiki changes.

**Status words.** Every interface below carries one:

- **implemented**: in code at the pin, with no test cited here.
- **tested**: a test at the pin holds it, named by file and line. Tests were read, not run, for
  this page.
- **live-verified**: a dated record of a live run says it worked. This page re-ran none of them,
  so each carries the record it comes from.
- **proposed**: written down, built nowhere.

**Unverified** marks a claim not checked against source.

## 1. Pins, and drift since the deep reads

This page reuses the predecessor deep reads (`inventory.md`, `predecessor-tankpit.md`,
`predecessor-osrs.md`, `predecessor-board.md`) and re-read, at the pins below, every source line
it cites for an interface it proposes to reuse.

| Repository | Read at | Tree identity checked | Deep read's pin | Drift in the read tree |
| --- | --- | --- | --- | --- |
| osrs-lab | `bc1f8a18554031afb0d8b6665fb97755ff1b9f7f` (origin main, 2026-11-28) | `brain/` tree `d8c82cba` | `8755109c` (`predecessor-osrs.md`), `69d65c59` (tech-wiki execution contract) | none: `brain/` is tree `d8c82cba` at all three. The inventory's `4b9df955` has `brain/` tree `8fa44a40`, already corrected by `predecessor-osrs.md` § 1 |
| API | `03e68d4f72e3f9a7555028562e01c8e8785cf8cc` (origin main) | TankpitBot `src` `553c7542`, `docs` `24f08155`, `tests` `56bb2087` | `ddc13599` (`predecessor-tankpit.md`, `inventory.md`) | none: all three trees are identical at both commits |
| fairy | `68daf8e` (origin main) for `app/src` and `docs/PLAN.md`; `f4b7301` (origin main, 2026-11-28) for `docs/cognition-research/architecture.md` | `app/src` tree `bc6cd813`; `architecture.md` blob `4fd84e47`, the same at `c253076` and `f4b7301` | `050df8e3` (`inventory.md`) | none in `app/src`. `architecture.md` is new since the first version of this page; its drift from PLAN.md's proposal is § 1.2 |
| MCPs | `b6dda42cec23271cdaa972e91a29166fc978d394` | read at file level only | none | `phone-companion` read at the lines cited |
| tech-wiki | `dc92fdc` | read at page level | none | the pages cited in § 4 and § 5 |

Paths below are under `brain/src/main/java/org/osrslab/brain/` for osrs-lab Java,
`clients/TankpitBot/src/tankpit_bot/bot/` for Tankpit Python, and `app/src/` for fairy unless they
name another root.

### 1.1 Drift found by re-reading

1. **Multi-step validation is tested, not in production use.** `inventory.md` § 3.2 calls the
   Coordinator "shipped code, tested", and `docs/PLAN.md` L410-421 describes its whole-plan
   simulation as the reusable piece. At the pin the only production constructor is
   `exec/SkillSession.java` L79, `new Coordinator(1, SkillDeadlines.MAXIMUM)`, and L95-99 build a
   one-step catalog of `skill_available` and `skill_outcome_observed` on every `begin`.
   `predecessor-osrs.md` § 1 already records this; re-confirmed. A phone planner that relies on
   whole-plan validation would be its first production use (§ 4.4).
2. **Most of `exec` is typed on the game.** `predecessor-osrs.md` § 7 lists `SequencePlanner`,
   `BoundSkill`, `SkillSequence` and `SkillRuntime` as contracts that transfer. At the pin they
   are bound to OSRS types: `GameView`, `GameAction`, `BoundSkill` or the `LOGGED_IN` game state
   appear 8 times in `exec/SkillRuntime.java`, 23 in `exec/SkillSession.java`, 15 in
   `exec/SkillSequence.java`, 8 in `activity/SequencePlanner.java` and 9 in `skill/BoundSkill.java`
   (`grep -c`). `SkillRuntime.observe` disconnects on any game state but `LOGGED_IN` (L79), and
   `SkillDeadlines.Activity` is the seven OSRS activity classes (L10). Only `exec/Contracts.java`,
   `exec/Coordinator.java` and `exec/SequenceLimits.java` are free of game types today. Reusing
   the rest means generifying it in place (§ 5.3), not copying it.
3. **The Coordinator has a fourth phase.** `predecessor-osrs.md` § 2 names the phases `PLANNING`,
   `READY` and `AWAITING`; the enum at `exec/Coordinator.java` L18 also has `NONE`, the phase while
   paused. No consequence here.
4. **The OSRS "HFSM" has one level of nesting.** `docs/PLAN.md` L422-424 says the brain's "HFSM"
   has no nested states and no memory of an interrupted activity. `activity/tutorial/TutorialStages.java`
   L12-28 is a stage machine wrapping another planner, which is one level of nesting, and its
   `reset()` forgets the entered stage on purpose so each activation resumes from observed
   progress (L22-23). PLAN.md is right that nothing remembers an interrupted activity; § 4.3 keeps
   that rule for the phone.
5. **The inventory's "nothing is shared as code" holds for three of four pairs.** `inventory.md`
   § 3 says the predecessors share contracts, not code, because they are Python, Java and
   TypeScript. Corvis OS's on-device planner is a second Java consumer of the osrs-lab brain at the
   same language level, so § 5 decides that this one pair shares code.
6. **Tankpit: no drift.** `bot/ai_strategy.py` `_select_owner_mode` is L197-273,
   `ai/scoring_types.py` `ReasonKind` has 40 members at L22-68 (counted), and `bot/tick_body.py`
   L126-129 and L197-203 are where `predecessor-tankpit.md` § 2 says.

### 1.2 fairy's architecture, and its drift from PLAN.md's proposal

fairy's column is `docs/cognition-research/architecture.md` (board task `88c71d62`), read at
fairy `f4b7301`; this page's first version was written before that file existed and read the
column from PLAN.md. Its § 1 (L37-48) splits ownership between the two pages: this page owns
the six-layer map, the interfaces re-read for reuse, the phone planner, the shared Java core and
the intent shape; `architecture.md` owns fairy's architecture verdict, her state, her world and
her performance interface. So the fairy column of § 2 cites `architecture.md` by section and line
and does not restate it. Everything `architecture.md` specifies is **proposed** (its L22); the
storybook `Sequence` stays the **implemented** and **tested** behavior today.

Drift between PLAN.md's proposal, which `inventory.md` § 1.4 and this page's first version read,
and `architecture.md`, as its § 4.3 table records it:

1. **"planner (capability-checked)"** (PLAN.md L282) becomes authored methods refined forward
   against her believed world, with **no separate whole-plan validator** (`architecture.md` § 4.2
   L162-168, § 4.5 L211-232).
2. **"nested state machine (resumes where it left off)"** becomes three life modes with separate
   gates plus at most one suspended objective, and "resumes" means re-refined from the current
   observation, never restored (§ 4.2 L124-135, L170-179).
3. **"goal scoring"** becomes utility arbitration with ordered tiers, a commitment margin, a closed
   reason vocabulary and ties broken only by a seeded stream (§ 4.2 L137-160).
4. **"Saved memory ... as separate injected modules"** (PLAN.md L322-323) becomes stores derived
   from one append-only event log (§ 5.1 from L255).
5. **The clip machine** leaves cognition for the player adapter of the animation line (§ 4.3).

## 2. The six layers, across the lineage

Each cell names the owning code, the line re-read, and its status. "Corvis" is the proposal this
page makes, built nowhere.

| Layer | TankpitBot (API) | osrs-lab brain | fairy (`architecture.md`, proposed; the storybook, implemented) | Corvis OS phone (proposed) |
| --- | --- | --- | --- | --- |
| **Objective**: what the agent is trying to make true | No objective record. The durable owner mode is the de facto objective, chosen once per tick by ordered predicates (`bot/ai_strategy.py` L197-273). The collect plan is a first-class object (`ai/intent.py` L1-34). **tested**: `tests/bot/ai/test_mode_gates.py` L162, L175 | A goal is a fact set: `Contracts.Proposal(revision, catalog, goals, steps)` refuses an empty goal set (`exec/Contracts.java` L40-48). **tested**: `exec/CoordinatorTest.java`. `TutorialStages.Goal` says what ends a run (L25-30). **live-verified** for one tutorial step per `brain/STAGES.md` L197-219 (2026-11-10, the first guide conversation; the run passed no stage) | Objectives compete under utility arbitration with ordered tiers and a commitment margin, one foreground and at most one suspended (`architecture.md` § 4.2 L137-160, L170-179; the `Objective` record § 5.7 from L451). **proposed**. Today the storybook has none; it picks weighted idle moments (`storybook/sequence.ts` L19-20). **implemented** | A request or event resolved into a goal fact set, the lifted `Proposal.goals`, with the request's own record kept beside it |
| **Information and state**: what is known, and how fresh | `DecideCtx`, one immutable context per decision (`ai/context.py` L40-49), built before the owner is chosen. **implemented** | Typed absence: every observed field is present-or-absent, never null (`observe/GameView.java` L7-26). Observation identity: epoch UUID per session, source revision, monotonic receipt age; a changed duplicate is refused (`exec/SkillRuntime.java` L75-101). **tested**: `skill/UnavailableControlsTest.java`, `exec/UnavailableInventoryTest.java` | A `WorldObservation` of typed facts with presence or absence and a world revision (`architecture.md` § 6.2, the interface at L592), and one append-only event log as the single owner of her history (§ 5.1 from L255). **proposed**. Today: two remembered picks, nothing across a reload (`storybook/sequence.ts` L39-40). **implemented** | Facts read by the executor's read capabilities, carried as the lifted `Observation(session, revision, observedNanos, facts)` (`exec/Contracts.java` L32-38). An unreadable inbox is absent, never empty (the `GameView` rule) |
| **Planning**: how a sequence of steps is chosen | None across steps. Every tick re-derives the decision; a committed collect plan survives flicker through `validate_collect_plan` (`ai/intent.py` L345) and one recorded release (L309-320). **tested**: `tests/bot/ai/test_intent.py` L158, L168 | Whole-plan simulation before any step: prerequisites against simulated facts, every step observable, the goal after the last (`exec/Coordinator.java` L77-106). **tested** (`exec/CoordinatorTest.java` L60), production one step only (§ 1.1 item 1). The planner seam `select`, `halt`, `interrupt`, `complete`, `recover`, `answer`, `unsent`, `reset`, which "never dispatches actions" (`activity/SequencePlanner.java` L9-95). **tested** | Authored methods refined forward against her believed world, each step re-checked on a fresh observation, and no separate whole-plan validator because her plans have one producer (`architecture.md` § 4.2 L162-168, § 4.5 L211-232). **proposed**. Today: a fixed transition table (`storybook/sequence.ts` L82-99). **implemented** | Declared method refinement in execution order, validated whole by the lifted Coordinator (§ 4.4) |
| **Decision and policy**: which option, and why | Ordered owner rules, with ranking only inside a rung; every decision carries one of 40 `ReasonKind` values (`ai/scoring_types.py` L22-68), rendered by one function (L129-147). **implemented** | Failure and stop codes as constants (`BRAIN_*` at `exec/Coordinator.java` L21-25, `SEQUENCE_*` at `exec/SkillSequence.java` L25-33); `select` and `interrupt` choose. **tested**: `exec/SequenceRecoveryTest.java` L156 | Scores as products of considerations, each with a reason code, minus habituation; ties broken only by a seeded stream; `linger` always a candidate (`architecture.md` § 4.2 L149-160). **proposed**. Today: a weighted pick that never repeats the previous one (`storybook/sequence.ts` L22-32). **tested**: `app/tests/storybook.test.ts` L40 | The deterministic core alone at first; a ranker or encoder later, inside the planner process (tech-wiki `corvis-os-offline-action-model-choice`) |
| **HFSM**: durable modes above the planner | A durable two-mode owner with separate entry and exit gates (`ai/mode_gates.py` `should_enter_collect` L25, `should_exit_collect` L102, `should_enter_hunt` L230, `should_exit_hunt` L418), a hold rule (`bot/ai_strategy.py` L266-273) and a manual pin (`ai/mode_controller.py` L116). **tested**: `tests/bot/ai/test_mode_gates.py` L162, L175 | A stage machine over the planner it wraps; nothing the planner reports passes a stage (`activity/tutorial/TutorialStages.java` L12-28). **tested**: `activity/tutorial/TutorialStagesTest.java`; **live-verified** per `brain/STAGES.md` L197-219 for one step | Three life modes, asleep, drowsy and awake, with entry and exit gates apart (`architecture.md` § 4.2 L124-135). **proposed**. Today: the storybook transition table with non-restarting touch preemption (`storybook/sequence.ts` L64-80). **tested**: `app/tests/storybook.test.ts` L24 | A session machine (idle, running, suspended, ended) written as one `SequencePlanner` wrapper, the `TutorialStages` pattern (§ 4.3) |
| **Execution**: one action, its deadline, its evidence | No decision while an action is in flight (`bot/tick_body.py` L126-129); state is committed only if the command was sent (L197-203); completion only on an authoritative server signal (`bot/completions.py` L1-8). **implemented** | One `Intent(session, sequence, observationRevision, capability)` per ready step (`exec/Coordinator.java` L154-171); the deadline runs from dispatch and polling never renews it (L174-179); the intent is claimed once on its exact frame (`exec/SkillSession.java` L169-184). **tested**: `exec/SkillSessionTest.java` L69 | One intent per step, the deadline from dispatch, the effect landing only at the performance's effect point, completion on observed world evidence (`architecture.md` § 4.2 L170-179, § 6.4 L697-704); the request is a `PerformanceRequest` (§ 7.1, L887-901). **proposed**. Today: `Sequence.step(ms)` advances painted poses, refusing a step outside 0 to 60,000 ms (`storybook/sequence.ts` L101-111). **tested**: `app/tests/storybook.test.ts` L62 | The privileged executor of the tech-wiki `corvis-os-native-execution-contract` page: atomic admission, an action id bound to its arguments, an `UNKNOWN` receipt when readback cannot prove the outcome. All **proposed** there, and not redefined here |

What the table shows:

- **The layering is the same in all three, and only osrs-lab separates every layer in code.**
  Tankpit fuses planning into per-tick derivation and keeps a single committed plan; the
  storybook fuses everything into one transition table; osrs-lab has one owner per layer
  (`predecessor-osrs.md` § 2) with the planner forbidden to dispatch (`activity/SequencePlanner.java`
  L9). fairy's `architecture.md` proposes the same separation for her (its § 4.1 diagram).
- **fairy and the phone part at two layers, for stated reasons.** Her objectives are generated by
  arbitration among needs; the phone's are requested. Her plans have one trusted producer, so she
  needs no whole-plan validator (`architecture.md` § 4.5 L211-232); the phone's plans may come
  from a remote or learned proposer, so it validates every one (§ 4.4 here). Below those two
  layers, both run one intent per step with a deadline from dispatch and completion on evidence.
- **Every predecessor completes on evidence, never on its own say-so**: Tankpit's server signals
  (`bot/completions.py` L1-8), osrs-lab's observed effects (`exec/Coordinator.java` L121-133), and
  the board's program-computed verdict (`predecessor-board.md` § 3). The phone keeps this rule.
- **Tankpit contributes rules, not interfaces.** Its interfaces are game-specific Python. What
  transfers are three rules: separate entry and exit gates for a durable mode, one closed reason
  vocabulary on every decision, and committing state only on a sent action.

## 3. The interfaces proposed for reuse

Each row is an interface § 4 and § 5 build on, the line re-read, its status and the drift from the
deep read. "Generify" means change the shared code so its game types become type parameters, with
OSRS supplying `GameView` and `GameAction` and Corvis supplying its own (§ 5.3).

| Interface | Source re-read | Status | Drift from the deep read | Reused as |
| --- | --- | --- | --- | --- |
| `Capability(name, requires, adds, removes)`, refusing a blank name and conflicting effects | `exec/Contracts.java` L12-20 | tested (`exec/CoordinatorTest.java`) | none | the capability record; Corvis's typed arguments, results and side-effect class are the execution contract's additions, attached per capability |
| `Catalog(version, capabilities)`, keyed by name | `exec/Contracts.java` L22-29 | tested | none | the one catalog, rendered to each edge |
| `Observation(session, revision, observedNanos, facts)` | `exec/Contracts.java` L31-38 | tested | none | the planner's view of phone state |
| `Proposal(revision, catalog, goals, steps)` | `exec/Contracts.java` L40-48 | tested | none | a method expansion offered for validation |
| `Intent(session, sequence, observationRevision, capability)` | `exec/Contracts.java` L50 | tested | none | the typed action id (§ 6) |
| Whole-plan acceptance: session, freshness, revision and catalog checks; simulation; `BRAIN_UNOBSERVABLE_STEP`; goal after the last step | `exec/Coordinator.java` L77-106 | tested; production one step (§ 1.1) | none | validation of every phone plan before its first write |
| Ready checks in order: goal, `BRAIN_PREREQUISITE_CHANGED`, `BRAIN_STEP_ALREADY_OBSERVED`, action limit, then one intent | `exec/Coordinator.java` L154-171 | tested | none | the conditional check before every step: no blind batch |
| Outcome clock from dispatch, never renewed | `exec/Coordinator.java` L174-179 | tested | none | per-capability deadlines |
| Sequence numbers kept across activations | `exec/Coordinator.java` L51-52, L167 | tested | none | action ids that never repeat within an epoch |
| Epoch, revision, receipt age, changed duplicate refused | `exec/SkillRuntime.java` L75-101 | tested (`exec/DisconnectOutcomeTest.java`) | typed on `GameView`; L79 checks `LOGGED_IN` | generify; the game-state check moves to the OSRS adapter |
| Explicit activation only | `exec/SkillRuntime.java` L116 | tested | typed on `BoundSkill` | resume after an interruption is an explicit begin (§ 4.3) |
| Planner seam | `activity/SequencePlanner.java` L9-95 | tested | typed on `GameView`, `BoundSkill` | generify; the Corvis planner implements it |
| Bounded recovery: outcome failures offered to `recover` within limits; the same failure on the same target ends the run; an unsent step is forgotten and replanned; an interrupt counts against actions, not recoveries | `exec/SkillSequence.java` L109, L118-130, L141-147, L222-239, L245-248, L277-282 | tested (`exec/SequenceRecoveryTest.java` L156) | typed on `GameView`, `GameAction` | generify, plus one rule for irreversible capabilities (§ 4.2, E3) |
| Limits: actions, run duration, recoveries | `exec/SequenceLimits.java` (imports only `Duration` and `Objects`) | tested (`exec/SequenceLimitsTest.java`) | none | as is |
| Activity-class outcome deadlines, positive and at most 3 minutes | `exec/SkillDeadlines.java` L6-19 | tested | the `Activity` enum (L10) is OSRS's | generify: the core keeps the range check; each domain declares its classes |
| Stage machine over a wrapped planner | `activity/tutorial/TutorialStages.java` L12-28 | tested; live one step | none | the pattern for the session machine; the class itself stays OSRS's |
| Separate entry and exit gates; hold until the exit gate fires | `bot/ai_strategy.py` L266-273; `ai/mode_gates.py` L25, L102, L230, L418 | tested | none | a rule for the session machine, no code |
| One closed reason vocabulary per decision | `ai/scoring_types.py` L22-68, L129-147 | implemented | none | a rule: every Corvis stop carries one code from the core's constants or the catalog's |
| Commit only on a sent action | `bot/tick_body.py` L197-203 | implemented | none | a rule: the planner records nothing for an intent the executor refused |
| Never restart an action in progress; queue the request | `storybook/sequence.ts` L64-65, L76-79 | tested (`app/tests/storybook.test.ts` L24) | none | a rule: a new request never preempts an admitted intent (§ 4.6) |
| Injected randomness and elapsed time, so a run replays | `storybook/sequence.ts` L42, L101-111 | tested (`app/tests/storybook.test.ts` L62) | none | a rule: the planner takes its clock and any chooser as injected inputs |

## 4. The phone task planner

### 4.1 The task

One concrete multi-step app task, chosen so each step is a capability the execution contract can
reach and so all three disturbances arise naturally:

> **"Send Sam the boarding pass."** Find the newest PDF in Downloads whose name matches "boarding
> pass", resolve Sam's email address, create a draft to Sam, attach the PDF, and send it.

The capability ids and their effects (proposed; the id grammar is § 6, the side-effect class is
the execution contract's addition):

| Capability | Requires | Adds | Removes | Side effect | Reached through |
| --- | --- | --- | --- | --- | --- |
| `files.document.locate` | | `file.located` | | read | a Corvis Binder service: DocumentsUI exposes no AppFunctions on GrapheneOS 2026111800 (tech-wiki `grapheneos-system-apps-expose-device-state-and-workspace-appfunctions`, its table) |
| `contacts.address.resolve` | | `recipient.resolved` | | read | a Corvis Binder service |
| `mail.draft.create` | `recipient.resolved` | `draft.open` | | reversible write | the kept email client; which client is an operator decision (execution contract § Needs a device or an operator decision) |
| `mail.draft.attach` | `draft.open`, `file.located` | `draft.attached` | | reversible write | the same client |
| `network.mobile_data.enable` | | `network.online` | | reversible write | Settings' `setDeviceStateItem`, only if a device overlay enables Settings' functions, which default off (same grapheneos page, § Which system apps declare a service) |
| `mail.draft.send` | `draft.attached`, `network.online` | `mail.sent` | `draft.open`, `draft.attached` | irreversible write | the same client |

Goal: `{mail.sent}`. Initial observation O1: `{network.online}`. The plan [locate, resolve, create,
attach, send] passes `Coordinator.accept`: each step's requirements hold in the simulated facts,
each changes something, and `mail.sent` holds after the last (`exec/Coordinator.java` L84-98).

Three disturbances:

- **E1, a changed prerequisite.** After `mail.draft.attach` is verified, Wi-Fi drops: O6 lacks
  `network.online`.
- **E2, an interruption.** A phone call rings while the draft is open. The user's call owns the
  phone; no write may run until it ends.
- **E3, bounded recovery.** `mail.draft.attach` times out once, and separately `mail.draft.send`
  times out with no readable proof either way.

### 4.2 The candidates on this task

| Candidate | E1 changed prerequisite | E2 interruption | E3 bounded recovery | Verdict |
| --- | --- | --- | --- | --- |
| **Fixed sequence** (a script or macro, or a planner that returns step k; today's phone practice is a remote agent calling one companion route at a time, each route verifying its own effect, as MCPs `phone-companion/src/main/java/org/corvis/phonecompanion/core/CheckRoutes.java` L19-22 re-reads the window until the control shows the wanted state) | With the Coordinator in front, `send` is refused `BRAIN_PREREQUISITE_CHANGED` before it goes (`exec/Coordinator.java` L158); the script has no other step, so the run stops. Without it, the send fails at the client | No notion of suspending; the script either keeps writing during the call or stops | Retry is written by hand per script, so the same failure on the same target repeats unless each script remembers it | Rejected as the planner: it cannot answer E1 |
| **HFSM per task** (Tankpit's durable modes, `TutorialStages`) | A transition "offline, then enable data" must exist in this task's machine, and again in every machine that sends anything. Orkin names this cost: when each goal held an embedded FSM, behavior could not be shared without branching each machine (Orkin 2006 p. 7) | Handled well: an outer state suspends the inner one | Per-state timeouts and limits, as the brain's stages have (`activity/tutorial/TutorialStages.java` L18-20) | Right for the session layer, wrong as the per-task planner: one machine per task duplicates transitions |
| **GOAP** (Orkin 2006: STRIPS-like actions with preconditions and effects, A* over action cost, replanning that records failures in working memory) | A replan from O6 finds `network.mobile_data.enable` because its effect satisfies `send`'s precondition (pp. 10-12) | No notion; needs the outer layer | Strong: after a failure the agent records what it learned and replans around it (p. 10, the blocked door) | Rejected as the phone default. Any catalog action whose effect satisfies a precondition is eligible, so a catalog of dozens of writes yields plans nobody wrote or reviewed, and the cost table becomes the safety policy. F.E.A.R. kept each character's Action Set small and its world state a fixed array (pp. 6, 12); the phone catalog grows with every app |
| **HTN** (SHOP2: methods decompose a task under a precondition, operators carry preconditions and effects, planning runs forward in execution order against the known current state, alternatives are tried in a stated order, a time limit returns the best plan so far; GTPyhop skips an already satisfied goal) | Re-refining the remaining task from O6 picks the authored method "ensure online, then send" when its precondition holds, else no method applies and the run stops with a reason (tech-wiki `shop2-htn-planner-forward-state-and-anytime-search`; `osrs-gtpyhop-prerequisite-planning` § Planning against declared methods) | Needs the outer layer; on resume, refinement from the current observation skips satisfied goals | GTPyhop's lazy lookahead replans with a bounded retry count (`osrs-gtpyhop-prerequisite-planning` § Planning and acting differ); the brain's repeated-failure rule bounds it further | **Chosen** (§ 4.4) |
| **Behavior tree** (Colledanchise and Ögren: a structure for switching between tasks that is modular and reactive, and generalizes earlier switching structures, arXiv 1709.00084v6 abstract) | A fallback node "ensure online" handles it if someone authored it | A higher-priority branch preempts | Retry decorators | Rejected: a tree commits node by node with no whole-plan check before the first irreversible write, and it would be a third framework beside the session machine and the Coordinator, which already re-evaluate on every observation (`exec/Coordinator.java` L154-171; `exec/SkillSequence.java` L136-147) |
| **Blackboard with an event log** (the board's append-only trail read through cursors, `predecessor-board.md` § 3) | Not a sequencer: it is where the changed fact is written | Not a sequencer | Not a sequencer | Not a planner. Its role is already filled: the planner's state is the lifted `Observation` read from the executor, and the executor's receipts are the append-only log, so a separate blackboard would be a second store of the same facts |
| **Utility arbitration** (Tankpit ranks within a rung, never across modes, `predecessor-tankpit.md` § 1) | Not a sequencer | Not a sequencer | Not a sequencer | Not a planner. It belongs to the objective layer, if two objectives ever compete for the phone; none does in this task |
| **A learned or remote proposer** (FunctionGemma, or a remote agent through the MCP bridge) | Proposes a new plan, which must pass `Coordinator.accept` like any other | Same as the others | Same | An optional proposer, never the planner: the offline action model page rejects FunctionGemma as the default chooser and puts every learned output behind the deterministic checks (tech-wiki `corvis-os-offline-action-model-choice` § Which are warranted). This is the LLM-Modulo split of tech-wiki `osrs-planning-architecture-evidence` |

### 4.3 The interruption, in detail

The brain's seam has `halt` (stop the run, `activity/SequencePlanner.java` L35) and `interrupt`
(replace the running skill with another step, L47), and no suspend. The phone needs suspend and
resume, and it is built from what exists rather than by adding a verb:

1. The session machine, a `SequencePlanner` wrapper on the `TutorialStages` pattern, observes
   `telephony.ringing` and halts the run with a typed reason.
2. An intent already admitted by the executor is not abandoned blind: the executor reads back and
   writes its receipt, `UNKNOWN` if the readback cannot prove the outcome (execution contract §
   Proposed record shapes, Cancellation).
3. The objective layer above the run keeps the suspended objective: one foreground objective and
   at most one suspended, as `predecessor-board.md` § 3 derives from the board's two-claim rule.
4. When the call ends, the objective layer begins a new run explicitly. The brain already refuses
   to start a run on a snapshot or a reconnect (`exec/SkillRuntime.java` L116), and the SCXML page
   says why history alone cannot resume: the world must be observed again and the step revalidated
   (tech-wiki `osrs-scxml-hierarchical-execution` § Application notes).
5. The new plan is refined from the observation after the call. If the draft is still attached it
   is [`mail.draft.send`]; if the user deleted it during the call it is the whole plan again. A
   step whose effect is already observed is never re-sent (`BRAIN_STEP_ALREADY_OBSERVED`,
   `exec/Coordinator.java` L159-162).

The suspended objective counts its attempts. After a bounded number it is dropped with a reason,
never retried as-is (the split-at-three analogue, `predecessor-board.md` § 3).

### 4.4 Decision

**The phone task planner is declared method refinement in execution order, the HTN family of
SHOP2 and GTPyhop, producing a `Proposal` that the lifted Coordinator validates whole before any
write, executed one intent at a time under the lifted sequence's bounded recovery, beneath a
session machine written on the `TutorialStages` pattern.**

Why:

- **Only authored methods run.** Every plan is an expansion someone wrote and reviewed, which is
  what a catalog of irreversible writes needs. GOAP's strength, composing sequences nobody wrote,
  is the risk on a phone that sends mail and changes settings.
- **E1 is answered by re-refinement, not by a branch in every task.** The Coordinator refuses
  `send` before it leaves (`exec/Coordinator.java` L158); the sequence forgets the unsent step and
  replans from the current observation, counted as a recovery (`exec/SkillSequence.java` L109,
  L277-282); the method library's "ensure online" method answers it once for every task that
  needs a network.
- **No blind batch.** The whole expansion is simulated before the first step
  (`exec/Coordinator.java` L84-98), and every step's prerequisites are checked again on a fresh
  observation before it is sent (L154-163). This is the brief's "local multi-action plans with
  conditional checks, no blind batches".
- **No new framework.** HTN refinement is one `SequencePlanner` implementation inside the existing
  seam; the session machine is another, wrapping it. The Coordinator, sequence and limits are the
  brain's, lifted.

**E3, and the one rule this adds.** The brain answers an outcome timeout by offering it to
`recover`, whose default replans from the timed-out observation (`activity/SequencePlanner.java`
L68-70; `exec/SkillSequence.java` L118-130). For `mail.draft.attach` that is right: a second
attach is harmless, and if it fails the same way on the same target the run ends
(`exec/SkillSequence.java` L245-248). For `mail.draft.send` it is wrong: `mail.sent` cannot be
proved by reading state, so the replan would send again. The execution contract already says an
`UNKNOWN` action is redone only as a new action id the planner issues after seeing the receipt.
So the lifted sequence's recovery gate reads the capability's side-effect class, and an
irreversible capability's timeout or lost outcome stops the run with its `UNKNOWN` receipt instead
of entering recovery. The rule lives once, in the lifted core, not in each planner. osrs-lab's
catalog declares its game actions reversible, so its behavior is unchanged. **Proposed.**

**What is new in production.** The phone would be the first production user of multi-step
`accept` (§ 1.1 item 1). The lift therefore generalizes `SkillSession`'s one-step plan to a
proposal of catalog capabilities, so OSRS planners keep proposing one step and the phone proposes
whole expansions through the same path. One composition path, not two. Its regression gate is
osrs-lab's own `exec` suite (33 test files under `brain/src/test/java/org/osrslab/brain/exec`) and
replay corpus.

### 4.5 `88c71d62`'s evidence, and what its verdict changes here

`88c71d62`'s first criterion names its evidence: it compares HFSM with utility arbitration, GOAP,
HTN, behavior trees and a blackboard "against the inventory's evidence and PLAN.md's proposal".
This page reuses that same evidence: `inventory.md` and the three predecessor deep reads it waited
on (`predecessor-tankpit.md`, `predecessor-osrs.md`, `predecessor-board.md`), and PLAN.md §
Architecture, each re-read at its source lines in § 1 to § 3. Its comparison is now written
(`architecture.md` § 3, the candidate table) and reuses this page's GOAP and behavior-tree sources
(Orkin 2006; Colledanchise and Ögren), so the two comparisons rest on one body of evidence.

Its verdict, read row by row against § 4.2 (`architecture.md` § 4.6, L233-247):

- **GOAP.** fairy rejects it on her own grounds, cheapest-plan repetition and costs as hidden
  personality. Her small closed catalog weakens the growing-catalog objection for her only; the
  phone's catalog grows with every app. **The phone row stands.**
- **Behavior trees.** It found no whole-plan validation formalism for a tree. **The row stands.**
- **Blackboard with an event log.** Both pages reject the blackboard as a second store of facts.
  fairy adopts the event log because she has no executor receipts to serve as one; the phone's
  log is its executor's receipts. **The two decisions agree.**
- **Utility arbitration.** Central for fairy because her objectives always compete; for the phone
  it stays at the objective layer, unneeded in this task. **The row stands.**

So `88c71d62` reopens no row of § 4.2, and § 4.4's decision stands.

### 4.6 What transfers from fairy, and why

fairy has no planner in code yet. What transfers is rules from the storybook, which is tested,
and from `architecture.md`, which is proposed:

| From fairy | Source | Transfers to the phone as | Why |
| --- | --- | --- | --- |
| A greeting in progress is never restarted, and a tap during a bridge is queued | `storybook/sequence.ts` L64-65, L76-79; tested `app/tests/storybook.test.ts` L24 | a new request never preempts an admitted intent; it waits for the receipt, as the brain defers a selection made while input is in flight (`exec/SkillSequence.java` L46-51, L157-168) | a half-sent action is the case the execution contract writes `UNKNOWN` for; preempting it creates one |
| Injected randomness and elapsed time | `storybook/sequence.ts` L42, L101-111; tested L62 | the planner takes its clock and any chooser as injected inputs, so a recorded run replays exactly | replay is how every predecessor proves behavior (`predecessor-osrs.md` § 6 replay corpus) |
| The decision layer names what to perform; the player owns how | `architecture.md` § 4.1 (its decision) and § 7.1 (L887-901); first in `inventory.md` § 1.1 | the planner names capability intents; the executor owns how they reach an app | the same split is the privilege boundary of § 6 |
| One foreground objective, at most one suspended, resumed by fresh refinement, dropped after three failed attempts | `architecture.md` § 4.2 L170-179, from `predecessor-board.md` § 3 | E2's suspension and the bounded re-attempt | the same rule on both pages keeps one description of resumption; it is the board's measured lifecycle reduced to one process |
| A world effect lands only at the performance's effect point; an interrupted performance before it changes nothing | `architecture.md` § 6.4 L697-700 | a capability's facts change only on the executor's receipt of the effect, never on dispatch | it is Tankpit's commit-on-send rule (§ 3) as fairy restates it, and the same rule the receipt carries |
| An expressive output is not a world capability, because a step that changes nothing is refused `BRAIN_UNOBSERVABLE_STEP` | `architecture.md` § 7.1 (the paragraph after the receipts, from L939) | a phone notification sound or haptic acknowledgement is a performance, not a catalog capability | keeps the catalog to steps with observable effects, as `Coordinator.accept` requires (`exec/Coordinator.java` L90-93) |

What does not transfer: needs, affect, life modes and utility arbitration over objectives (phone
objectives are requested, not generated; `architecture.md` § 4.2), the player adapter, and
weighted idle variety. A phone must never act at random; the
storybook's weighted pick (`storybook/sequence.ts` L22-32) is right for a companion's idle life and
wrong for an executor of user requests.

## 5. Runtime, library or contract, and in which language

### 5.1 The platforms as they are

| Platform | Language and build | Re-read |
| --- | --- | --- |
| Pixel 8 (Corvis OS) | Java at release 17, built by MCPs maketools with every artifact pinned by sha256 | `phone-companion/java.json` (`"release": 17`, its `_comment` on sha-pinned artifacts) |
| osrs-lab brain | Java at release 17, Gradle `java-library`, one dependency (gson) | `desktop-input/java-module.gradle` L1-8; `brain/build.gradle` L1-14 |
| fairy, on the Pi 4 (moonstone) | TypeScript in a browser page | `app/Makefile` L1-12 |
| API (TankpitBot) | Python | `predecessor-tankpit.md` header |

### 5.2 The options

| Option | Cost | Benefit | Decision |
| --- | --- | --- | --- |
| **One shared runtime** (a service the three call) | The phone and fairy must run offline (brief clause 3), and the phone's own privilege split already needs two processes (§ 6) | none the brief asks for | Rejected |
| **A Rust core** compiled for Android (NDK and JNI), the Pi browser (wasm) and Python (pyo3) | A binding layer per platform, each a passthrough wrapper of the kind ruling `73180031` forbids; a rewrite of the tested Java brain, with the old and new paths alive during migration; three new toolchains beside `java.json`'s pinned JDK and SDK; the executor would still call every Android API through JNI | Memory safety the JVM already gives; no measured speed need: `accept` is set arithmetic over a plan's steps and tens of facts (`exec/Coordinator.java` L84-97) | Rejected |
| **A shared Java library** for the two JVM consumers, osrs-lab and the Corvis planner | Generifying four classes (§ 1.1 item 2) and one composition path (§ 4.4), gated by osrs-lab's suite | The Coordinator, sequence, limits and observation identity already exist, tested, at the same language level as the phone | **Chosen** |
| **A shared contract alone** for fairy and API | fairy's kiosk browser cannot load a JVM library, and TankpitBot's decision code is game-specific Python | Rules and record shapes carry over at no cost | **Chosen** for those two |

### 5.3 The owning implementation of each reused concern

The domain-neutral core is lifted out of osrs-lab `brain` into its own module in osrs-lab, which
stays its owner because the code originated there. osrs-lab's brain depends on it with OSRS's
`GameView`, `GameAction` and activity classes as type arguments; the Corvis planner depends on a
sha-pinned jar of the same module, the way `phone-companion/java.json` pins every other artifact.
No copy is vendored into MCPs, and no class keeps an OSRS-only twin.

| Concern | One owning implementation | Canonical contract | Edges that render it | Forbidden |
| --- | --- | --- | --- | --- |
| Capability, catalog, observation, proposal, intent | the lifted core (`exec/Contracts.java`, moved, not copied) | the Java records | AIDL parcelables for planner to executor, and JSON Schema for the MCP bridge, both rendered from the catalog (execution contract § Schema format) | a phone-only record set; a hand-written AIDL or JSON Schema beside the catalog |
| Whole-plan validation, one intent, outcome clock | the lifted core (`exec/Coordinator.java`) | its decisions and `BRAIN_*` codes | none | a second validator in the executor or the bridge |
| Observation identity: epoch, revision, receipt age, typed absence | the lifted core (`exec/SkillRuntime.java`, generified; the `LOGGED_IN` check at L79 moves to the OSRS adapter) | `EXECUTION_*` codes | none | a phone-specific runtime |
| Bounded composition and recovery | the lifted core (`exec/SkillSequence.java` and `exec/SequenceLimits.java`, generified, with the irreversible rule of § 4.4) | `SEQUENCE_*` codes | none | retry logic in a planner or the executor |
| The planner seam | the lifted core (`activity/SequencePlanner.java`, generified) | its eight methods | none | a second planner interface |
| Activity-class deadlines | the lifted core keeps the range check (`exec/SkillDeadlines.java` L12-19); each domain declares its classes | durations of at most 3 minutes, bound at activation | none | a deadline renewed by progress |
| Phone task methods (the HTN library) | the Corvis planner module | its methods, each a precondition and an expansion into catalog ids | none | a method that names a capability outside the catalog |
| Session machine | the Corvis planner module, one `SequencePlanner` wrapper | its states and halt reasons | none | a separate HFSM framework |
| Typed arguments and results, side-effect class, admission, id binding, receipts | the Corvis executor, per the execution contract (proposed there) | one argument record per capability, declared once in the catalog | AIDL, JSON Schema, and the AppFunctions `GenericDocument` adapter at the AppFunctions edge (execution contract § Schema format) | any argument shape declared outside the catalog |
| Chooser model, if one is ever trained | inside the planner process (tech-wiki `corvis-os-offline-action-model-choice`) | it chooses among valid expansions; its output passes `accept` | none | a chain of models falling back to rules |
| fairy's architecture, state, world, behavioral vocabulary and performance interface | fairy, as `architecture.md` § 1 (L37-48) assigns them to that page | its type sketches: `SemanticIntent` (L866), `PerformanceRequest` (L887-901), `PerformanceReceipt` (L922), `WorldCapability` (L674) | none | a phone catalog entry for a fairy gesture; a restatement of her types on this page |
| Stop and reason codes | the core's existing constants, unrenamed, plus catalog codes per capability | the code strings | none | renaming a code, which would need an alias |

**fairy's side of the decision.** fairy shares the record shapes and the rules of § 3, not code.
`architecture.md` § 4.5 (L211-232) decides that she needs no whole-plan validator: her plans have
one producer, her own forward refinement over authored methods, and her one untrusted source, the
optional interpreter, may propose only an objective, never a plan. So she consumes no build of
the Java core, and no Java-to-JavaScript compiler is proposed. Her contracts are re-expressed in
TypeScript with their own tests (`architecture.md` § 4.4). The phone's method refinement (Java)
and hers (TypeScript) are two implementations in two runtimes with no common VM, and they differ
in what each owns: hers picks among methods by utility score (`architecture.md` § 4.2 L162-168),
the phone's by authored order, with every plan validated by the Coordinator. So they are two
domain planners behind one contract, not one concern forked. No runtime holds two implementations
of a concern.

**API's side.** No API service consumes the core. TankpitBot's three rules (§ 2) are adopted as
design rules. A future remote planner reaches the phone through the MCP bridge with JSON Schema
rendered from the catalog, and the phone validates its proposal with the same `accept`, so no
server re-implements the validator.

## 6. Typed action ids, and inference kept apart from the executor

### 6.1 The discrete outputs

Every output of the intelligence layer, on the phone and on fairy, is one typed intent naming one
capability from a versioned catalog. Nothing it emits is free text or a screen coordinate.

- **Capability id.** `Capability.name`, non-blank (`exec/Contracts.java` L14), and the catalog's
  key (L26-27). Proposed grammar: `<surface>.<object>.<verb>` in lowercase, as in § 4.1
  (`mail.draft.send`). The catalog version moves whenever an id's arguments, effects or
  side-effect class change, so a proposal planned on an older catalog is refused
  `BRAIN_STALE_CATALOG` (`exec/Coordinator.java` L83).
- **Action id.** The intent's `(session, sequence)` (`exec/Contracts.java` L50): the run's epoch
  UUID (`exec/SkillRuntime.java` L97) and a sequence that activation never resets
  (`exec/Coordinator.java` L51, L167). The execution contract's admission binds this id to its
  capability and canonical arguments (proposed there).
- **Decided-on revision.** The intent carries the observation revision it was decided on
  (`exec/Coordinator.java` L170), so the executor can refuse an intent planned on stale state.
- **Arguments and result.** One typed record per capability, declared in the catalog (execution
  contract, proposed).
- **On fairy.** Her discrete behavioral outputs (a nod, a wave, an expression, a goal, a task, an
  animation) take the same shape. Her `PerformanceRequest` carries the identity fields above, an
  epoch, a sequence never reset within it and the world revision it was decided on, and names
  ids from her own versioned vocabulary rather than free text or coordinates (`architecture.md`
  § 7.1 L887-901; the intents at L866, the storybook's vocabulary in § 7.3 from L971). It is
  performed by her player adapter, which holds no privilege, and answered by a typed
  `PerformanceReceipt` (L922). A world step she takes is a `WorldCapability` in a versioned
  catalog, the lifted `Capability` shape (§ 6.4, L674). This page fixes the shape; her vocabulary
  and parameters are owned there.

### 6.2 The process boundary

```
event sources ──> PLANNER PROCESS (no dangerous permission)
                   lifted core: Coordinator, sequence, limits, observation identity
                   Corvis: HTN methods, session machine, optional chooser model
                        │  one Intent + its typed arguments, over Binder
                        ▼
                  EXECUTOR (priv-app, holds EXECUTE_APP_FUNCTIONS)
                   catalog check, argument validation, atomic admission
                   AppFunctions calls, own Binder services, readback, receipt
                        │  receipts, and read capabilities' results as observations
                        ▼
                  back to the planner
VISUAL PROVIDER (platform signed: input injection, frame capture) is a separate component
the executor never becomes, for OSRS and other unmodified apps.
```

- **Inference never holds authority.** Any model runs inside the planner process, which holds no
  executor permission (execution contract § Transport and who holds each privilege). A model's
  output is a proposal; it must pass `Coordinator.accept` in the planner, and each resulting
  intent must pass the executor's own catalog and argument checks. The executor does not trust
  the planner's validation, and reads the caller's uid from Binder.
- **The executor runs intents, never plans.** It admits one intent at a time; the plan, its
  conditional checks and its recovery live in the planner. This is what keeps a batch from being
  blind: no multi-step request ever reaches the privileged side.
- **The same process split holds with no model at all.** The smallest offline proof of concept
  (board task `26a3db14`) is the § 4.1 task run by the deterministic core alone.

## 7. Unverified, and what needs a device or a measurement

- The lift itself: that generifying `SkillRuntime`, `SkillSession`, `SkillSequence`,
  `SequencePlanner`, `BoundSkill` and `SkillDeadlines` keeps osrs-lab's `exec` suite and replay
  corpus green. Measured by that suite, not argued here.
- That the lifted core, built at release 17 by Gradle, links into the phone's maketools build and
  dexes cleanly for the Pixel 8. A build check.
- Multi-step `accept` in production: tested only (§ 1.1 item 1). The proof of concept is its first
  live run.
- Whether the kept email client exposes draft, attach and send as AppFunctions, intents or a
  Binder service, and whether a sent mail can be read back (the execution contract's open item).
- Whether Settings' device-state functions are enabled on the built image (default off), which
  decides whether `network.mobile_data.enable` exists as a native capability.
- Every planning and validation latency: no source here publishes one for the phone. Timed on the
  device under tech-wiki `corvis-os-inference-benchmark-protocol`.
- Every live result named in § 2, which this page carries from dated documents and did not re-run.

## Sources outside the repositories

- Jeff Orkin, "Three States and a Plan: The A.I. of F.E.A.R.", Game Developers Conference 2006.
  Read from the mirror `https://www.gamedevs.org/uploads/three-states-plan-ai-of-fear.pdf`
  (sha256 `72965c88cbb2fd4185834e5aebd36a969960452878b75ff484daf2dc849a143b`, fetched 2026-11-28
  with `web_scrape_download`, text by `pdftotext -layout`). Cited: p. 1 (the three states Goto,
  Animate and UseSmartObject), p. 6 (Goal Sets and Action Sets), p. 7 (goals with embedded FSMs),
  p. 10 (replanning with working memory; GOAP's four differences from STRIPS), p. 11 (cost per
  action and A*), p. 12 (a fixed-size world-state array; procedural preconditions).
- Michele Colledanchise and Petter Ögren, "Behavior Trees in Robotics and AI: An Introduction",
  arXiv `1709.00084v6` (2022-10-25), abstract, read through `scholarly_arxiv_search` on
  2026-11-28.
- tech-wiki at `dc92fdc`: `corvis-os-native-execution-contract`,
  `corvis-os-offline-action-model-choice`, `grapheneos-system-apps-expose-device-state-and-workspace-appfunctions`,
  `shop2-htn-planner-forward-state-and-anytime-search`, `osrs-gtpyhop-prerequisite-planning`,
  `osrs-scxml-hierarchical-execution`, `osrs-planning-architecture-evidence`.
