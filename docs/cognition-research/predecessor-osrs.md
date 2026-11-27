# Predecessor: the OSRS lab brain, read in full

Board task `583f4619`, under goal `bdc36996`. The inventory (`inventory.md` § 3.2) read the
`exec` package, one `activity` file, `RUNTIME.md` and `SKILLS.md`. This page covers all nine
packages and all 18 design documents, so the architecture task `88c71d62` can take its planner
and execution contract from what the code does now, not from what a dated checkpoint says.
Nothing in osrs-lab changes.

Pinned at osrs-lab `8755109cfe66bcc580347f93073d359a31243542` (2026-11-27). Paths are under
`brain/` and source paths under `brain/src/main/java/org/osrslab/brain/`. The main source has
80 Java files and 6,547 lines (`find`, `wc -l`). The spec's count of 79 was one short. Tests:
103 files and 12,431 lines under `brain/src/test/java`, plus 5 shared fixture readers under
`brain/src/sharedTest`.

How it was read:

- **In full:** all 18 documents, all seven `exec` files, `activity/SequencePlanner.java`,
  `act/GameAction.java`, `observe/GameView.java` and `ControlMeaning.java`, and the skill
  contract files `BoundSkill`, `ActionBinding`, `EntityBinding`, `GatherSkill`, `TalkSkill`,
  `AdvanceDialogueSkill` and `PressRun`, plus `AttackNpcSkill` L60-134.
- **Partly:** `TutorialStages`, `CraftPlanner`, `progression/Planner`, `nav/Pathfinder`,
  `login/LoginRun` and `trace/ViewDecode`. Each was read at its class documentation and at the
  lines this page cites.
- **Header only:** every other file, at its class documentation and signatures. § 8 has a Read
  column saying which.
- **Tests:** read by method name across `exec`, and by body where this page cites a line.

**The brain tests were not run for this page.** Every pass count this page quotes is one a
document reports from a dated fleet run, and is marked as such. **Unverified** marks a claim
not checked against source or tests.

## 1. What the code proves today, and what is only a checkpoint

The documents are dated checkpoints, each true when written (`README.md` L156 says the
historical checkpoints keep their original measurements). Several no longer describe the
code. Read against source at the pin:

| Document says | Code at the pin | Verdict |
| --- | --- | --- |
| "The coordinator itself never retries. SkillSequence can accept an explicit planner recovery for an outcome timeout ...; other failures stop" (`README.md` L39-40). `RECOVERY.md` L9-13 says recovery is requested "only for BRAIN_OUTCOME_TIMEOUT". | `SkillSequence.observe` also recovers from `EXECUTION_OUTCOME_LOST` and `EXECUTION_ROUTE_CLOSED` (L118-130). It replans a step whose prerequisites changed before it was sent (L109, L277-282) and answers an input refusal (L222-239). `SequencePlanner.recover` replans from the timed-out observation by default (L68-70). | Historical. The coordinator itself still never retries; the sequence replans within bounds (§ 5). |
| "Distinct game ticks advance revisions" (`RUNTIME.md` L17). | `SkillRuntime.observe` takes the adapter's own source revision and receipt time, independently of the optional native tick (L75-101). | Historical. Superseded by `OBSERVATION_REQUIREMENTS.md` L116-136 and L298-303. |
| "30-tick outcome deadline", "30 actions and 300 observed ticks" (`RUNTIME.md` L24-27, `SKILLS.md` L37-41). | `SkillDeadlines` holds seven elapsed durations, up to 3 minutes each (L7-18). `SequenceLimits` holds an action count, an elapsed duration and a recovery count (L7-21). | Historical. Superseded by `DEADLINES.md`. |
| Movement watchdog "6 ticks after the acknowledgement" (`README.md`; test names in `DeliveryProgressTest` L34). | `SkillSession.MOVEMENT_WINDOW` is 3.6 s of monotonic time after the input-delivery acknowledgement (L31, L210-215). | Historical in the names; the code is in durations. |
| `PROGRESSION.md` is titled "Recorded crafting, equipment and interface progression" (L1). | The `progression` package is a separate wants-to-steps planner (`Planner.java` L18-34) that no brain document describes. Its design is in osrs-lab `PLAN.md` L1388-1406, phase 1 of five, board task `ae2a3614`. | The name collides; the package has no brain doc. |
| `Contracts.Proposal` and `Coordinator.accept` validate multi-step STRIPS-like plans (§ 2). | The only production constructor is `SkillSession`'s `new Coordinator(1, SkillDeadlines.MAXIMUM)` (L79). It makes a one-step catalog of two facts, `skill_available` and `skill_outcome_observed`, on every `begin` (L95-99). Multi-step plans appear only in `CoordinatorTest` and `FixtureReplayTest` (`grep -rn "new Coordinator("`). | Shipped and tested, but production runs one step per plan. |

**What is live-verified, from the documents only (unverified here):**

- One Talk-to conversation: `RUNTIME.md` L36-43, 2026-10-30.
- Tutorial gathering, walking and dialogue steps: `SKILLS.md` L52-73.
- A native fire and a cook: `COOKING.md` L37-63.
- The first Gielinor Guide step: `STAGES.md` L197-219, 2026-11-10.
- Cow-field combat runs on loki, cited in javadoc throughout `SkillSequence`, `BoundSkill` and
  `AttackNpcSkill`, dated 2026-11-16 to 2026-11-19.

**What is not live-verified:**

- The whole tutorial objective: `STAGES.md` L221-235.
- A live recovery after a fire rejection: `RECOVERY.md` L71-78 and `COOKING.md` L84-86.
- Any phone run: `OBSERVATION_REQUIREMENTS.md` L17-18 and L444.
- The progression planner in a run: osrs-lab `PLAN.md` L1406 puts its wiring in phase 3.

The test account was restricted on 2026-10-31 (`LOGIN.md` L3-16). Later live runs use other
accounts (aeroplane003 to aeroplane007, named in javadoc).

## 2. The planner and execution layers, as the code owns them

Four layers, each owned by one class, with no game I/O below the adapter.

1. **Coordinator** (`exec/Coordinator.java`). It is a pure state machine with one owner.
   - Modes are `PAUSED`, `ACTIVE`, `COMPLETE` and `FAILED`. Phases within `ACTIVE` are
     `PLANNING`, `READY` and `AWAITING` (L17-18).
   - `activate` binds an outcome deadline without resetting intent sequence numbers (L52-66).
   - `accept` validates a whole plan before any action is eligible (L77-106):
     - the session and freshness of the observation (L79-81);
     - the plan's revision and the catalog's version (L82-83);
     - each step's prerequisites against simulated facts, with its effects applied
       (L84-97);
     - every step must change something observable (`BRAIN_UNOBSERVABLE_STEP`, L90-93);
     - the goal must hold after the last step (L98).
   - `observe` treats an identical revision and time as a duplicate that never dispatches
     (L112-114). A reversed revision fails (L115).
   - While `AWAITING`, a step counts as verified only when its effects are observed (L121-133).
     The last step must also show the goal (`BRAIN_OUTCOME_GOAL_LOST`, L128).
   - `ready` checks, in order (L154-171):
     - the goal (complete);
     - the next step's prerequisites (`BRAIN_PREREQUISITE_CHANGED`);
     - a step whose effect is already observed (`BRAIN_STEP_ALREADY_OBSERVED`);
     - the action limit.

     Only then does it emit one `Intent` carrying the observation revision it was decided on.
   - `checkClock` fails `BRAIN_OUTCOME_TIMEOUT` once the elapsed time since dispatch reaches the
     deadline. "Polling never renews it" (L174-179).
2. **SkillSession** (`exec/SkillSession.java`). It maps one `BoundSkill` into a one-step
   Coordinator plan (L85-101). It owns:
   - the single-use dispatch claim on the exact frame (L169-184);
   - the movement window after delivery (L195-201, L210-215);
   - lost outcomes (L114-123);
   - the observation-silence watchdog (L204-219).
3. **SkillRuntime** (`exec/SkillRuntime.java`). It owns observation identity:
   - an epoch UUID per uninterrupted logged-in session (L97) and source revisions (L75-101);
   - the run clock (`RunClock`, L33-55);
   - a real `ScheduledExecutorService` watchdog that runs without game events (L58-68);
   - a monitor the adapter holds across the claim and its native input (L164-170);
   - disconnect (L182-189) and close (L226-234).
4. **SkillSequence plus a SequencePlanner** (`exec/SkillSequence.java`,
   `activity/SequencePlanner.java`). The sequence composes skills under one run's limits. The
   planner chooses: it "supplies objectives and explicitly permitted recovery; it never
   dispatches actions" (`SequencePlanner.java` L9-10).

Above the sequence, a planner may itself wrap another planner. `TutorialStages` is a stage
machine that admits or halts on every observation and leaves the action choice to the planner
it wraps (`TutorialStages.java` L12-28, `STAGES.md` L16-26). This is the hierarchy:

- an outer state machine of stages, with prerequisites, a success check and a timeout;
- over an inner planner that picks the next skill;
- over a skill with typed availability, action and outcome;
- over a one-step coordinator that owns one intent.

Separately, `progression/Planner` plans long-horizon wants into ordered steps from pinned
knowledge, dispatching nothing (§ 4). It is not yet wired to any sequence.

## 3. Observed preconditions and observation requirements

- **Typed absence everywhere** (`observe/GameView.java` L7-26). Every observed field has explicit
  availability; null is refused (L17-21):
  - native tick, stage and overlay are `OptionalInt`;
  - position, controls, inventory, equipment, collision grid and combat are `Optional`.

  "A present empty list means observed empty contents" (L10). Entity and control addresses
  refuse negatives in favor of explicit absence (L48-73). `OBSERVATION_REQUIREMENTS.md`
  L232-238 and L357-370 give the reason: an empty container must never stand for an unreadable
  one, and an unavailable control observation "cannot authorize an interface-dependent action"
  (L366-368).
- **Meaning, separate from native address** (`observe/ControlMeaning.java` L8-64). A dialogue part
  (speaker, body, option with a one-based ordinal, continue, waiting, present), an inventory
  slot, or the hitpoints orb. "Captions and the mere presence of a dialogue surface are not page
  content" (L30-32). The point is that a phone OCR producer and the RuneLite producer fill the
  same meaning without inventing each other's widget identities (`OBSERVATION_REQUIREMENTS.md`
  L78-88, L187-195).
- **Each skill owns its own preconditions; there is no universal prerequisite.**
  - `SkillSession` no longer requires a world position for every skill
    (`OBSERVATION_REQUIREMENTS.md` L5-9).
  - `EntityBinding.available` needs observed controls, a position, no open dialogue, and exactly
    one current match of id, index, name and operation within the declared distance (L20-35).
    For an object the bound tile is also required (L26).
  - `GatherSkill.available` adds an observed inventory, the tool carried or worn, the exact
    product baseline and a free slot (L16-20).
- **Identity is re-established at dispatch, not remembered.** Every `action(state)` re-runs
  availability on the dispatch frame and throws `SKILL_*_CHANGED` when it fails:
  `TalkSkill.java` L22-25, `AdvanceDialogueSkill.java` L66-69, `AttackNpcSkill.java` L130-133.
- **Tests:**
  - `ObservationRequirementsTest` removes only player positions from recorded dialogue
    transitions (`OBSERVATION_REQUIREMENTS.md` L384-390).
  - `UnavailableControlsTest`, `UnavailableInventoryTest`, `UnavailablePositionsTest`,
    `UnavailableProgressTest`, `UnavailableTickTest`, `UnavailableControlAddressesTest` and
    `UnavailableEntityAddressesTest` each withhold one reading and require a refusal.
  - `ObservationMutationTest` and `RecordBoundaryTest`.

## 4. Progression, typed skills and the planner seam

- **The skill contract** (`skill/BoundSkill.java` L9-54). Each skill declares:
  - `activity()`, which selects its outcome deadline;
  - `name()`;
  - `available(state)`, the dispatch prerequisite;
  - `complete(state)`, its own observable outcome;
  - `action(state)`, a typed `GameAction`;
  - `moves(state)`, whether the action must move the player, which arms the movement window
    (L25);
  - `lost(sent, previous, state)`, an outcome ruled out after dispatch (L41);
  - `loss(...)`, which code it fails with (L54).

  Thirty skills implement it (§ 8). Completion is always an exact observed consequence, never a
  stage value or a click count. Examples:
  - `GatherSkill.complete` needs that exact product's count above baseline (L21-23).
  - `AttackNpcSkill.complete` needs selected XP up while the bound definition and index is the
    local target, with equipment conserved (L73-77).
  - `AdvanceDialogueSkill.complete` needs a changed readable page, so "Please wait" is not
    success (L59-64).
- **Lost outcomes** (`AttackNpcSkill.lost`, L93-102). An attack is lost when:
  - the bound instance vanished while it was in sight;
  - it shows a health bar while not fighting the player;
  - the game dropped a fight it began.

  "Unobserved combat is not a loss" (L89-90). `OutcomeLostTest` L64-175 holds each case,
  including the sequence replanning from a lost outcome as from a timeout.
- **Actions** (`act/GameAction.java` L20-72). There are ten kinds (L28-29). The constructor
  requires exactly the target family each kind needs and refuses conflicting ones (L33-50).
  `Target` names what an action operates (runtime index, else id and tile, else a walk's
  destination), so "the same step on the same target" is decidable (L64-72).
  `ActionTargetEvidenceTest` holds it.
- **The planner seam** (`activity/SequencePlanner.java` L10-95):
  - `select(Context)`. The context carries the observation and the one verified completion
    just made (L20-27).
  - `halt(state)`, read on every observation (L35).
  - `interrupt(state, running)`, a step that preempts the running skill (L47).
  - `complete(state)`, `progress()`, `recover(Failure)`, `answer(Failure)`, `unsent(Failure)`
    and `reset()` (L49-95).

  Implementations in brain are `TutorialStages` and `CraftPlanner`. The observer adapter holds
  `InstructionSkills`, `CombatLoopPlanner`, `FireGoalPlanner`, `DoorPlanner`,
  `FetchItemPlanner` and `GuideStepPlanner` (`grep -rln "implements SequencePlanner"`). Those
  are outside brain and **unread here**.
- **Progression planner** (`progression/Planner.java` L18-59). It plans `Want.Reach`,
  `Want.Hold` and `Want.Wear` from an observed `CharacterState` into ordered `Step`s (`Gather`,
  `Process`, `Claim`, `Equip`).
  - It chooses the method giving the most experience per action at the current level.
  - It claims a one-time reward first unless that reward is circular.
  - Every fact is a `Method` pinned to an OSRS Wiki page and revision (`Pin`, `F2pKnowledge`).
  - The `Plan` records each method it set aside, with a `PROGRESSION_*` reason.
  - It refuses on an unobserved skill, an unreachable level, an unsourced item, a circular want
    or a slot conflict (L45-49).

  `PlannerTest`, `PlannerEdgeTest` and `ProgressionValuesTest` hold it. The commit history
  reports 11 of 2,363 mutants left alive in one fleet job before the follow-up tests (osrs-lab
  `db996202`). **No production caller**; wiring it is phase 3 of osrs-lab `PLAN.md` L1406.
- **Backend-neutral decisions** (`skill/PressRun.java` L14-85). A run of presses is decided from
  successive readings. It proposes a press only once its control resolved from the reading in
  hand, and the driver resolves it again before every effect. `login/LoginRun` implements it
  for login, stand and logout (L19-34), with `LOGIN_STEP_TIMEOUT` per phase.

## 5. Recovery, deadlines and watchdogs

- **Outcome deadlines** (`exec/SkillDeadlines.java` L7-31). There are seven activity classes,
  each a positive duration of at most 3 minutes (L13-18). `manualReference()` gives interaction
  18 s, walking 18, gathering 36, item combination 18, world creation 54, item on object 18 and
  fight 90 (L26-29). These are "initial engineering limits ..., not latency guarantees" (L21-25).
  - The deadline is bound at activation and starts at dispatch. It is never renewed by partial
    progress, fresh frames or delivery acknowledgement (`DEADLINES.md` L24-31,
    `Coordinator.checkClock` L174-179).
  - A boundary expiry is inclusive, and a failed attempt cannot be revived by a later
    observation (`DEADLINES.md` L29-31).
  - Tests: `MonotonicOutcomeTest`, `CoordinatorDurationTest`, `ActivationDeadlineTest`,
    `SkillDeadlinesTest` and `RuntimeDeadlineTest`.
- **Observation silence** (`SkillSession.checkClock` L204-219, `SkillRuntime` L58-68). Elapsed
  time since the last fresh receipt at or past `idleNanos` fails
  `EXECUTION_OBSERVATION_TIMEOUT`. The runtime's scheduler polls it with no game event.
  `SkillRuntimeTest.realSchedulerExpiresAConversationWithoutAnotherGameEvent` (L85) and
  `closeCancelsTheRealSchedulerAndRejectsFurtherInput` (L107) use a real executor.
- **Receipt age** (`SkillRuntime.observe` L80-82). An expired, future or reversed receipt fails.
  Processing time cannot reset a frame's age. `RuntimeObservationAgeTest` L22-117 holds six cases,
  including "a late delivery cannot bridge an expired watchdog interval" (L117).
- **Movement window** (`SkillSession.java` L31, L124-133, L195-215). For a skill whose action
  `moves`:
  - The window opens only when the adapter acknowledges delivery for the exact claimed frame.
  - A position or inventory change seen even during delivery fulfils it.
  - A missing reading is never progress.
  - `DeliveryProgressTest` L34-140 and `MovementDurationTest` L12 hold it.
- **Run limits** (`exec/SequenceLimits.java` L7-21, `SkillRuntime.RunClock` L33-55). A run has an
  action count, a whole-run duration and a recovery count. A settling window of 3 s (L13) bounds
  a screen still changing between actions. Once failed, the run clock latches (L45).
  `SequenceDurationTest`, `RuntimeSequenceClockTest` and `SequenceLimitsTest` hold it.
- **Bounded replanning, not retry** (`exec/SkillSequence.java`):
  - **Outcome failures.** A timeout, a lost outcome or a closed route is offered to
    `planner.recover` within the action and recovery limits (L118-130).
  - **The same failure twice on the same target ends the run.** If the step answering a failure
    fails for the same reason on the same `Target`, the run ends unanswered (`repeated`,
    L245-248). The javadoc records the case that made the rule: a Take retried through the same
    menu ten times (L52-59). `SequenceRecoveryTest` L69 and L89, `SequenceRefusalTest` L86 and
    `RouteClosedTest` L90-99 hold it.
  - **Steps that were never sent.** A step whose prerequisites changed before it was sent, or
    whose input was refused, is forgotten by the planner (`unsent`). It is replanned from the
    current observation and counted as a recovery (L109, L222-239, L277-282).
  - **Watchdog failures and disconnects never enter recovery.**
    `SequenceRecoveryTest.observationWatchdogNeverEntersRecovery` (L156) and
    `DisconnectOutcomeTest` L13-41 hold it.
  - **Preemption.** `planner.interrupt` ends the running skill with `SEQUENCE_INTERRUPTED` and
    begins the new step. It counts against the action limit, not the recovery limit (L141-147).
  - **Deferral.** A selection made while the last action's input is still in flight is deferred
    to the next observation. If that observation no longer allows it, it is replanned (L157-168,
    L325-329).
  - **Completion.** The goal can show on the observation after the one that completed the skill.
    The run then ends complete instead of replanning (L150-155).
- **Disconnect** (`SkillRuntime.disconnect` L182-189). It clears the frame, the native tick and
  the run clock. The next logged-in frame gets a new epoch (L97). Nothing starts a run but an
  explicit `begin` (L116). `DisconnectOutcomeTest.logoutStopsASequenceBetweenSkillsAndNeverRestartsIt`
  (L13) holds it.
- **The stage machine's timeout** (`TutorialStages.check` L148-171). It counts native ticks from
  stage entry and stops `STAGE_TIMEOUT` (L170). The other stop reasons are progress unobserved,
  unknown or reversed, position unobserved, area unrecorded and tick unobserved (L149-161).
  `STAGES.md` L137-144 states these per-stage timeouts still use native ticks pending migration.

## 6. Identity, dispatch and tracing

- **Revision and epoch identity** (`SkillRuntime.observe` L75-101):
  - A revision below the last fails `EXECUTION_REVISION_REVERSED` (L85).
  - The same revision with a changed payload fails `EXECUTION_DUPLICATE_CHANGED`; with the same
    payload it only checks the clock (L86-88).
  - A known native tick below the last fails (L90-92). A receipt time below the last fails
    (L93).
  - `SourceObservationTest` L22-65 holds that frames within one native tick may each carry new
    evidence, and that a repeated source frame does not consume settling.
- **One intent, claimed once** (`SkillSession.claimDispatch` L169-184).
  - The action is held for one claim on the exact frame it was decided on. A claim on any other
    frame fails `EXECUTION_DISPATCH_STALE` and fails the attempt. A claim with nothing pending
    throws `EXECUTION_NO_DISPATCH`.
  - `SkillRuntime.claimDispatch` is `synchronized`, and the adapter holds that monitor across
    the claim and its native call (L164-170, `RUNTIME.md` L10-15).
  - `SkillSessionTest.repeatedObservationPreservesExactlyOneUnclaimedDispatch` (L69) and
    `stalePausedAndExpiredIntentsCannotBeClaimedForDispatch` (L151) hold it.
- **Dispatch on the accepted observation** (`Coordinator.dispatch` L146-151,
  `SkillSequence.sent` L302-311). A plan accepted on an observation is dispatched on that same
  observation. The javadoc cites trace a027c262, where 33 of 35 steps had gone out two ticks
  late. `CoordinatorTest.aPlanIsDispatchedOnTheObservationItWasAcceptedOnAndNoOther` (L60)
  holds it.
- **Tracing** (`trace/`):
  - `ViewJson` and `ViewDecode` form the one strict codec. `decode` refuses any schema but
    `tutorial-4` and any missing or extra field, with no compatibility reader (L46-50,
    L134).
  - `TraceLines` reads a trace line by line, never whole, after two tools ran out of heap on a
    907 MB trace.
  - `TraceFixture` cuts deterministic replay fixtures from a run's trace.
  - `TraceActivity` counts idle ticks and names each idle stretch by the step before it. A tick
    whose position, inventory or combat is unobserved is not counted idle.
  - Tests: `TraceRecordsTest`, `TraceLinesTest`, `TraceFixtureTest` and `TraceActivityTest`.
- **Replay corpus** (`MANUAL_PLAYTHROUGH.md` L16-37, `brain/src/sharedTest/.../ManualEpisodes.java`).
  It holds 25 hash-pinned intervals of the operator's recorded play. Each replay supplies
  recorded observations to the real `SkillSession`. The documents say every time that replay
  "does not prove those outcomes would follow from the proposed intent alone in a live client"
  (`COMBAT.md` L64-66).

## 7. What fairy should reuse as contracts

The contracts below transfer. The OSRS-specific skills, widget addresses, collision flags and
tutorial catalog do not.

| Contract | Source | What it gives fairy |
| --- | --- | --- |
| Typed absence: unavailable is not empty, and zero is observed | `GameView.java` L7-26, `OBSERVATION_REQUIREMENTS.md` L232-238 | Sensed facts kept apart from unknowns: no camera means "appearance unobserved", never "nothing to see" (brief stream 4 and the dress example). |
| Meaning separate from producer address | `ControlMeaning.java` L8-64 | One percept schema that a microphone, a touch screen or a simulated world each fill from their own evidence, without inventing each other's fields. |
| Epoch, source revision and monotonic receipt time; a changed duplicate refused | `SkillRuntime.java` L75-101 | Request ids, epochs and stale-response rejection for slow interpretation (stream 5). A reply decided on an older revision is refused, not applied. |
| A skill as availability, action, observed outcome, moves, lost and loss, with an activity-class deadline | `BoundSkill.java` L9-54, `SkillDeadlines.java` L7-31 | An activity such as fetching the umbrella: available while the umbrella is observed in her world, complete when held, lost when it is gone. No completion by timer or animation end. |
| One intent per decision, claimed once on the exact frame | `SkillSession.java` L169-184 | One performance request per decision, never re-sent by a repeated frame. |
| A deadline from dispatch, never renewed by progress; an independent silence watchdog | `Coordinator.java` L174-179, `SkillSession.java` L204-219 | Bounded "thinking" and activity waits: never frozen, and never one loop forever. |
| The same failure twice on the same target ends the attempt; bounded recoveries; preemption counted apart | `SkillSequence.java` L118-147, L245-248 | The anti-repetition rule the brief asks for in stream 3: cap retries, replan, and never repeat the act that just failed the same way. |
| The planner seam: select, halt, interrupt, complete, recover, answer, unsent, reset | `SequencePlanner.java` L10-95 | The boundary between what she wants to do and how it runs, with preemption (`interrupt`) and an outer gate (`halt`). |
| An outer state machine over an inner planner | `TutorialStages.java` L12-28, L97 | Durable life modes (asleep, awake, sheltering) gating the activity planner. This is the "HFSM over planner" layering, already built and tested. |
| Long-horizon wants planned from observed state with pinned, sourced knowledge and set-aside reasons | `progression/Planner.java` L18-59, `Pin.java` | Goals such as "be dry" planned from her world's object facts, each fact with provenance, and every rejected option explained. |
| Idle and loop measurement from the trace | `trace/TraceActivity.java` | An evaluation metric for stream 8: idle and repeated stretches named by the decision before them. |

**Unverified for fairy:**

- Whether fairy (TypeScript, single-threaded) should port these Java classes or re-implement the
  contracts. That is a decision for `88c71d62`. The `synchronized` monitor has no direct
  JavaScript analogue.
- Whether the one-step-per-plan use of the Coordinator (§ 1) or its full multi-step validation
  is the right shape for fairy. Only the one-step form has run against a live client.
- Every live result in § 1. Those are the documents' records; this page re-ran none of them.

## 8. Every package, file and document

Read: **F** in full, **P** at the cited lines plus the class documentation, **H** at the class
documentation and signatures. Status: **shipped** means production code with tests;
**shipped, unwired** means tested but with no production caller in the repository. Transfer:
**contract** means reuse the shape, **no** means it is OSRS-specific.

### Packages

| Package | Files (main / test) | Role | Status | Transfers? |
| --- | --- | --- | --- | --- |
| `act` | 1 / 3 | Typed action and its target identity | shipped | contract (action kinds no) |
| `activity` | 4 / 4 | Planner seam, the stage machine, the crafting planner | shipped | contract (tutorial catalog no) |
| `exec` | 7 / 33 | Coordinator, session, runtime, sequence, limits, deadlines | shipped | contract |
| `login` | 3 / 2 | Backend-neutral login, stand and logout run | shipped | no (`PressRun` shape yes) |
| `nav` | 1 / 1 | Bounded cardinal collision search | shipped | no (grid-specific) |
| `observe` | 11 / 15 | Immutable observation with typed absence and meaning | shipped | contract |
| `progression` | 12 / 3 | Wants-to-steps planner over pinned knowledge | shipped, unwired | contract |
| `skill` | 34 / 32 | Thirty bound skills, bindings, inventory effects, `PressRun` | shipped | contract (skills no) |
| `trace` | 7 / 10 | Strict codec, line reader, fixture cutter, idle accounting | shipped | contract |

### Source files

| File | Read | Role | Status | Transfers? |
| --- | --- | --- | --- | --- |
| `act/GameAction.java` | F | Ten action kinds; target family enforced; `Target` identity | shipped | contract |
| `activity/SequencePlanner.java` | F | The planner interface the sequence calls | shipped | contract |
| `activity/crafting/CraftPlanner.java` | P | Dialogue, an optional interface, one declared recipe (L75-84) | shipped | no |
| `activity/tutorial/TutorialStage.java` | H | Nine recorded stages, with values, map squares and timeouts | shipped | no |
| `activity/tutorial/TutorialStages.java` | P | Stage machine wrapping a planner; halt on every observation | shipped (live: one step) | contract |
| `exec/Contracts.java` | F | Capability, Catalog, Observation, Proposal, Intent records | shipped | contract |
| `exec/Coordinator.java` | F | Pure plan validation, single-intent ownership, outcome clock | shipped | contract |
| `exec/SequenceLimits.java` | F | Action, duration and recovery limits; settle window | shipped | contract |
| `exec/SkillDeadlines.java` | F | Seven activity-class outcome durations | shipped | contract |
| `exec/SkillRuntime.java` | F | Epoch, revision, receipt age, run clock, real watchdog | shipped | contract |
| `exec/SkillSequence.java` | F | Bounded composition, recovery, interrupt, deferral | shipped | contract |
| `exec/SkillSession.java` | F | One skill to one intent; claim, movement, lost, silence | shipped | contract |
| `login/LoginControl.java` | H | Controls the login run presses | shipped | no |
| `login/LoginReading.java` | H | One backend-neutral login reading | shipped | no |
| `login/LoginRun.java` | P | Login, stand and logout as a `PressRun` | shipped | no |
| `nav/Pathfinder.java` | P | Cardinal route search through walls and doors | shipped | no |
| `observe/CombatObservation.java` | H | XP, NPC targeting, health bars, style | shipped | no |
| `observe/ControlIdentity.java` | H | Expected interface identity before layout | shipped | no |
| `observe/ControlMeaning.java` | F | Dialogue part, inventory slot, hitpoints meaning | shipped | contract |
| `observe/DialogueView.java` | H | Page lines compared by meaning and content | shipped | contract (idea) |
| `observe/GameView.java` | F | The shared immutable observation | shipped | contract |
| `observe/HintArrow.java` | H | What the game's hint arrow marks | shipped | no |
| `observe/InventoryCounts.java` | H | One aggregation rule with checked addition | shipped | no |
| `observe/InventoryObject.java` | H | Inventory source bound to a scene target | shipped | no |
| `observe/InventoryPair.java` | H | Two exact inventory slots bound before execution | shipped | no |
| `observe/Surroundings.java` | H | Contested NPCs, ground items, other planes | shipped | no |
| `observe/Vitals.java` | H | Hitpoints and food, unknown rather than zero | shipped | contract (idea) |
| `progression/CharacterState.java` | H | Observed experience, owned, worn, claimed | shipped, unwired | contract |
| `progression/F2pKnowledge.java` | H | Pinned mining and smithing facts | shipped, unwired | no |
| `progression/Knowledge.java` | H | The one method registry, in preference order | shipped, unwired | contract |
| `progression/Method.java` | H | Repeatable or reward method; needs and gives | shipped, unwired | contract |
| `progression/Pin.java` | H | A fact's wiki page and revision | shipped, unwired | contract |
| `progression/Place.java` | H | Where a method is carried out | shipped, unwired | no |
| `progression/Plan.java` | H | Steps, expected state, set-aside reasons | shipped, unwired | contract |
| `progression/Planner.java` | P | Plans wants into steps; refusals named | shipped, unwired | contract |
| `progression/Skill.java` | H | Mining and smithing enum | shipped, unwired | no |
| `progression/Slot.java` | H | Eleven worn slots | shipped, unwired | no |
| `progression/Step.java` | H | Gather, Process, Claim, Equip | shipped, unwired | contract |
| `progression/Want.java` | H | Reach, Hold, Wear | shipped, unwired | contract |
| `skill/ActionBinding.java` | F | Sealed target revalidated at dispatch | shipped | contract |
| `skill/AdvanceDialogueSkill.java` | F | Continue one readable page | shipped | no |
| `skill/AttackNpcSkill.java` | P | One attack; XP on the bound target; lost rules | shipped | contract (lost idea) |
| `skill/BoundSkill.java` | F | The skill contract | shipped | contract |
| `skill/CastSpellOnNpcSkill.java` | H | Compound cast with exact rune cost | shipped | no |
| `skill/ChooseDialogueSkill.java` | H | Choose an option; verify the declared page | shipped | no |
| `skill/ChooseStyleSkill.java` | H | Select a combat style | shipped | no |
| `skill/ClimbSkill.java` | H | Staircase or ladder to a plane or level | shipped | no |
| `skill/CloseInterfaceSkill.java` | H | Close and wait for the whole group to go | shipped | no |
| `skill/ControlBinding.java` | H | Exact visible control and operation | shipped | no |
| `skill/CraftRecipe.java` | H | Inputs, product, tools, baseline | shipped | no |
| `skill/CraftSkill.java` | H | One making action verified by its inventory effect | shipped | no |
| `skill/DefeatNpcSkill.java` | H | An attack whose outcome is the defeat | shipped | no |
| `skill/EntityBinding.java` | F | One observed NPC or object, revalidated; face-to-face | shipped | contract (idea) |
| `skill/EquipItemSkill.java` | H | Equip; verify the worn slot and inventory transfer | shipped | no |
| `skill/FinishFightSkill.java` | H | Finish a fight already under way | shipped | no |
| `skill/GatherSkill.java` | F | Gather; exact product increase | shipped | no |
| `skill/InventoryEffect.java` | H | Sealed recipe or item-use effect | shipped | no |
| `skill/ItemOperationSkill.java` | H | One held item's own operation | shipped | no |
| `skill/ItemUseOutcome.java` | H | Declared inventory changes and an appearance | shipped | contract (idea) |
| `skill/ObjectOperationSkill.java` | H | One object operation; caller's outcome | shipped | no |
| `skill/OpenTabSkill.java` | H | Open a tab; content group visible | shipped | no |
| `skill/PressRun.java` | F | Backend-neutral press decisions from readings | shipped | contract |
| `skill/ReceiveItemSkill.java` | H | Withdraw or buy one; count above baseline | shipped | no |
| `skill/SpellOnNpc.java` | H | Spell control plus NPC instance | shipped | no |
| `skill/TakeGroundItemSkill.java` | H | Take a ground item; moves when off-tile | shipped | no |
| `skill/TalkSkill.java` | F | Start a conversation reached face to face | shipped | no |
| `skill/TeleportSkill.java` | H | Teleport; any other tile is success | shipped | no |
| `skill/TradeSkill.java` | H | Open a shop interface | shipped | no |
| `skill/TransportSkill.java` | H | Take a transport to its destination tile | shipped | no |
| `skill/UseItemOnGroundItemSkill.java` | H | Use an item on a ground item | shipped | no |
| `skill/UseItemOnObjectSkill.java` | H | Use an item on an object | shipped | no |
| `skill/UseItemsSkill.java` | H | Item on item | shipped | no |
| `skill/UseObjectSkill.java` | H | Open a declared interface from an object | shipped | no |
| `trace/CombatJson.java` | H | Combat field codec | shipped | no |
| `trace/ControlMeaningJson.java` | H | Control meaning wire codec | shipped | contract |
| `trace/TraceActivity.java` | H | Idle ticks named by the step before | shipped | contract |
| `trace/TraceFixture.java` | H | Deterministic replay fixtures from a trace | shipped | contract |
| `trace/TraceLines.java` | H | Line-at-a-time trace reader | shipped | contract |
| `trace/ViewDecode.java` | P | Strict `tutorial-4` decoder, no compatibility | shipped | contract |
| `trace/ViewJson.java` | H | The one encoder | shipped | contract |

### Design documents (all read in full)

| Document | Role | Status at the pin | Transfers? |
| --- | --- | --- | --- |
| `README.md` | Coordinator contract and checkpoint index | Mixed: the hierarchy is current; L36-40 on retries and ticks is historical | contract |
| `RUNTIME.md` | 2026-10-30 single conversation runtime, live | Historical (ticks as revisions, tick deadlines) | contract (ownership) |
| `SKILLS.md` | 2026-10-30 reusable skill sequences, live corrections | Historical (tick limits, "without retries") | contract (failures) |
| `PROGRESSION.md` | 2026-11-02 crafting, equipment and interface contracts | Historical checkpoint; not the `progression` package | no |
| `OBSERVATION_REQUIREMENTS.md` | Typed absence, meaning and revision contract shared by PC and phone | Current; its remaining-migration items L70-99 are proposed | contract |
| `RECOVERY.md` | 2026-10-30 bounded fire-location recovery | Historical (recovery now wider, § 5); live recovery unverified | contract (bounds) |
| `DEADLINES.md` | Activity outcome durations and the movement window | Current | contract |
| `STAGES.md` | Tutorial stage machine | Current; one step live, whole objective unverified | contract (layering) |
| `ITEM_USE.md` | 2026-10-30 item-on-item knowledge and execution | Historical; general knowledge provider proposed | contract (provenance) |
| `COOKING.md` | 2026-10-30 native fire and cooking | Historical; corrected predicate not re-run live | no |
| `COMBAT.md` | Combat observation, one attack, defeat, the combat loop | Current; the loop lives in observer | contract (lost outcomes) |
| `EQUIPMENT.md` | 2026-11-02 equipment and dialogue outcomes | Historical counts; contract current | no |
| `INTERFACE_CRAFT.md` | Object interface plus crafting composition | Current contract, historical counts | no |
| `LOGIN.md` | 2026-10-31 account restriction | Historical fact | no |
| `MAINLAND.md` | Manual mainland gathering reference | Historical evidence | no |
| `MANUAL_PLAYTHROUGH.md` | The 25-interval replay corpus | Current corpus | contract (replay) |
| `NOTIFICATION_CRAFT.md` | Notification then crafting composition | Current contract, historical counts | no |
| `SPELLS.md` | Spell targeting and Wind Strike replay | Current contract; live casting unverified | no |
