# Predecessor: the Corvis board's coordination lifecycle, traced

Board task `14577c5a`, under goal `bdc36996`. The inventory (`inventory.md` § 3.3) read six files
of the board's coordination code. This page follows one real task, `4c2b83db`, through the code
that wrote each row of its trail. It then reads the layers around the board: supervision, the
manager, the lead, the worker lifecycle, the digests, handoff and compaction. For each layer it
says whether it is shipped and running, shipped and switched off, retired, or only proposed.
Last, it derives the single-process analogue fairy can use. Nothing in MCPs changes.

Pinned at MCPs `7906c1260889bb9f23e5f8643f9a0e572d3782c0` (2026-11-27). Paths starting
`agent-tasks/` or `types/` are under `packages/db/src/`. Paths starting `session_audit/` are
under `packages/session-audit/src/`, and `tools/` is `taskboard-mcp/src/tools/`. Other paths are
from the repository root.

How to read the status words:
- **running**: shipped, and the hub job or tool that runs it was on when measured.
- **switched off**: shipped, but its hub family or room switch is off.
- **retired**: replaced in code, with the replacement named.
- **proposed**: written in a plan, not shipped.

## 0. What is live, measured 2026-11-27T22:16Z

`task_rooms` at 2026-11-27T22:16Z reported:
- **Rooms:** 11 project rooms, **0 switched on**, and every supervisor entry off. Room
  coordination's note says "Operator 2026-11-08 explicitly requested all rooms and supervisors
  off". Room fairy reads "supervisor opus-super-fairy (off)".
- **Hub families:** `room-supervision` OFF, `leads` OFF, `manager-maintenance` OFF and
  `harness-follow` OFF. `manager-audit` is on, "without which no task closes". `digests`,
  `session-verbs` and `core` are on.
- **Fairy's audit record:** "audits 29: 15 passed, 14 partial or failed (48%)" in the last seven
  days.

So the board's writers and the audit program run today. The supervisor and lead programs are
shipped but are not running. The hub runner's schedule is `scripts/fleet/hub-jobs.json`:

| Job | Line | Every | Gated by a room switch |
| --- | --- | --- | --- |
| `pass-{room}` | L388 | 900 s | yes |
| `lead-{room}` | L420 | 60 s | no (its family is off) |
| `supervisor-ends`, `supervisor-exits` | L452, L468 | on request, 60 s | no |
| `task-deliveries` | L516 | 3600 s | no |
| `manager-audit-{node}` | L548 | 120 s | no |
| `operator-digest` | L660 | 900 s | no |

## 1. One task's real lifecycle: `4c2b83db`

`4c2b83db` was the fairy inventory. Its trail, as `task_feed` printed it, has twelve rows: ten
status changes and two notes. A refusal throws before any write, so the refused attempts to close
it (`TASK_PLAN_PAGE_UNRECORDED`) left no row. The code for each row:

| Instant (2026-11-27Z) | Row | The code that wrote it |
| --- | --- | --- |
| 20:21:30 | submitted, then claimed at the same instant (`claim=true`), two rows | `agent-tasks/submit.ts` `submitClaimedAgentTask` L189-205 calls `submitAgentTask` L276-349, then the canonical claim writer `claimAgentTaskById` (`agent-tasks/claim.ts` L265-301) in the same transaction |
| 20:30 | note | `agent-tasks/post.ts` `postAgentTaskUpdate` L205 |
| 21:06:40 | claimed -> audit | `agent-tasks/status.ts` `updateAgentTaskStatus` L133; `agent-tasks/closure-landing.ts` L37-39 |
| 21:09:06 | note (a repair) | `post.ts` L205 |
| 21:09:27 | audit -> open, verdict `67305050` PARTIALLY VERIFIED | `session_audit/review/audit_mode.py` under `manager-audit`; recorded by `agent-tasks/verdicts.ts` `recordAgentTaskVerdict` L131-162 |
| 21:09:34 | claimed | `claim.ts` L265, retake (below) |
| 21:10:03 | claimed -> audit | `status.ts` L133 |
| 21:13:27 | audit -> open, verdict `58c37c1f` | `verdicts.ts` L131, `reopenAudited` L477 |
| 21:16:25 | claimed | `claim.ts` L265 |
| 21:17:02 | claimed -> audit | `status.ts` L133 |
| 21:23:27 | audit -> done, verdict `4321a7d5` VERIFIED, released the waiting edge on `88c71d62` | `verdicts.ts` `passAudited` L405; `agent-tasks/closure-release.ts` `releaseOnClosure` L61 |

The same mechanism ran again today on this goal's other two reads. At 22:15:18 and 22:16:02
`583f4619` and `39e57c0a` passed (`VERDICT: VERIFIED`), and the audit program posted
`BLOCKER CLOSED` on `88c71d62` for each.

### 1.1 Filing

`checkAgentTaskSubmission` (`submit.ts` L99-134) runs every gate before anything is written:
- the room is not archived (L103), not intake (L104-105) and the title passes (L106-107);
- a typed definition is required and decoded (L108-113), and its references are verified
  (L117);
- the host marker (L125-126), duplicate (L127-128), links and root-cause gates (L131-132).

Then `submitAgentTask` writes:
- the row (INSERT L290-304) and one `submitted:` trail row carrying only the title (L306-319);
- the definition revision and the filing decision on the operator's rulings (L320-324);
- the declared `RELATED` / `DISTINCT FROM` links (L332-338) and root causes (L341-347).

**Goals** (`agent-tasks/goals.ts` L1-20) bound the open work:
- `ACTIVE_GOALS_PER_ROOM = 3` (`types/agent-goal.ts` L25), counted under a per-room lock.
- A goal with outstanding tasks is refused closing (`goals.ts` L203-208).
- A goal therefore closes on "no work left", never on criteria. § 2 has what the plan says about
  that.

### 1.2 Claim, lease and the claim count

`claimSetSql` (`claim.ts` L67-97) is the one SET clause both claim doors use:
- `lease_expires_at` is `now() + leaseSeconds`, or null for no expiry (L72-73).
- `previous_claimant` keeps the holder being replaced (L79).
- `claim_count` rises only when a different label claims: "A worker retaking its own task ...
  spends no claim" (L80-87). That is why `4c2b83db` was claimed three times and still read
  `claims: 1`.
- The claim carries a now line (L92) and clears a lapsed holder's wait (L95).

The two doors:
- **Next in room** (`claimNextAgentTask` L172-200): `FOR UPDATE SKIP LOCKED` (L193), so two
  sessions never win one row.
- **By id** (`claimAgentTaskById` L265-341): an UPDATE guarded by the claimable predicate
  (L278-286). A miss is inspected so the caller learns which rule refused (L302-340).

Claimable means "`status = 'open'`, or a reclaimable status whose lease has passed"
(`agent-tasks/errors.ts` L55-60). `isAgentTaskLeaseReclaimable` (`types/agent-task.ts` L141-155)
is its in-code twin.

Each label holds at most two tasks. `assertTwoClaimsPerLabel` (`agent-tasks/two-claims.ts`
L49-72) counts held tasks, a lapsed lease included, except the one being claimed (L59).

A task claimed by three different workers without closing is **split due**:
- `SPLIT_CLAIM_THRESHOLD = 3` (`agent-tasks/split-due.ts` L44).
- The reason is in its docstring: task `5b4bfd8d` was "claimed twelve times with a thread of 109
  posts: each worker read the whole thread before starting, so each reached the context ceiling
  sooner" (L5-11).
- A split-due task is refused to every claim and listed for its lead to split (L18-28).
- The reserved rooms `main`, `operator` and `events` are exempt (L30-34).

Tests: `tests/agent-tasks/claim-history.test.ts` L153 ("spends no claim when a worker retakes its
own task"), `two-claims.test.ts` L89 and L113, `split-due.test.ts` L105 and L116, and
`lease.test.ts` L58 and L140 (all under `packages/db/`).

### 1.3 Posts and events

Every write is a trail row in `agent_task_updates`, appended by `appendTrailRow`; a row is never
edited. Two readers:
- `task_feed`: newest first, for catching up.
- `task_events`: oldest first from a keyset cursor (`agent-tasks/events.ts` L1-30,
  `listAgentTaskEvents` L277).

The cursor is `(created_at, id)` at microsecond precision, minted by SQL, so "since I last
looked" never skips or repeats a row (L21-30). The docstring's reason: on 2026-09-04 a session
"posted a claim contradicting" a closure that had landed three minutes earlier (L12-19).

### 1.4 Waits and dependencies

`88c71d62` (the architecture) waits on `4c2b83db` and on the three deep reads. A wait is an
`agent_task_blockers` edge, and `waiting` is a status nobody can claim (`agent-tasks/waiting.ts`
L1-30):
- **Entering a wait:** `settleWaits` (L139-160) lists the live waits on outstanding tasks
  (L151-160). A landing in `open` that still has live waits lands `waiting` instead (L20-22).
- **Leaving a wait:** the closing transaction of the last blocker returns the waiter to `open`
  (`returnFreedWaiters` L219-234). The UPDATE applies only when no live edge and no deploy wait
  remain (L275-285).
- **Audit is not a release:** "a closure awaiting its audit has not been accepted yet, and waking
  a waiter on a verdict that may be reopened is how a false start propagates"
  (`closure-release.ts` L15-17).

So `88c71d62` stays `waiting` after `4c2b83db`, `583f4619` and `39e57c0a` closed, until this
task closes.

### 1.5 Closure: done lands in audit

`updateAgentTaskStatus` (`status.ts` L133) runs, in this order:
1. `closureAdmissionRefusal` (L350-362): every criterion mapped by CHECK lines that parse.
2. The decision gate `assertClosureSettled` (L363): no unjudged or contradicting decision.
3. `assertNoReproducingFailure` (L364).
4. The plan-page gate `assertPlanPageRecorded` (L365), which reads `agent_task_deliveries`
   (`agent-tasks/plan-gate.ts` L1-23). That record is written by the hourly `task-deliveries`
   job (`session_audit/delivery_job/__init__.py` L1-12).
5. `assertQueryChecksAnswer` (L366-367), last because it is the costliest.

Then:
- **Landing:** `closureLanding` turns a done into `audit` everywhere but room `operator`
  (`closure-landing.ts` L37-39).
- **Writes:** `settleWaits` (L372), the UPDATE (L378-407), `releaseOnClosure` only on a terminal
  landing (L410-418), the trail row (L421-431) and the outcome (L434-436).
- **Legal arcs:** `VALID_AGENT_TASK_TRANSITIONS` (`types/agent-task.ts` L182-215). `audit` has no
  caller arc out; done, failed and cancelled have none at all (L213-215).

The closure the audit judges is **the trail row of the landing itself**
(`agent-tasks/audited-closure.ts` L1-12, `lockAuditedClosure` L72). A re-closure after a
send-back replaces it with a newer row.

Tests: `closure-landing.test.ts` L15 and L21. `verdict-settlement.test.ts` L188: "lets no caller
move a task out of audit, the claimant included".

### 1.6 Review, verdict and reopen

**The review** is a model's judgment, recorded as data (`agent-tasks/closure-reviews.ts` L1-27,
`recordClosureReview` L125):
- It answers one question per criterion: do the CHECK lines decide that criterion as written?
- Any session but the closer's may record it (L15-18).
- On `4c2b83db`, review `ef69e8e2` came from Fairy2. Review `630c9e26` came from
  `manager-audit-1127`, the manager pass's own reviewer. That reviewer is one model invocation
  per closure (`session_audit/manager_run/reviews.py` L1-8).

**The verdict** is computed by a program, with no model in the path:
- `session_audit/review/audit_mode.py` L1-30 runs it under the `audit-verifier` identity.
  - A closure whose binding review rejects a criterion gets its verdict at once, with no check run
    (step 2). Both reopens of `4c2b83db` were of this kind: each verdict reads "criterion 1:
    partly met - none run; held short of met by review", naming `ef69e8e2` at 21:09:27 and
    `630c9e26` at 21:13:27.
  - Otherwise every CHECK line runs, and `session_audit/review/computed_verdict.py` L1-24 turns
    their outcomes into one judgment per criterion. The worst judgment is the word.
- It runs inside the `manager-audit` pass (`session_audit/manager_run/audits.py` L1-15).
- The board accepts a verdict only from that identity (`agent-tasks/audit-verifier.ts` L1-17 and
  L41; `verdicts.ts` L135-143). Every criterion needs exactly one judgment with evidence
  (L219-252).
- The verdict's word is chosen in SQL as the most severe judgment's (L310-333).
- VERIFIED closes the task `done` and releases its waiters (`passAudited` L405).
- Any other word reopens it (`reopenAudited` L477). Each unmet criterion gets a typed cause:
  evidence, criterion, stale-premise or real-miss (`agent-tasks/send-backs.ts` L1-18,
  `recordSendBack` L140).

Tests: `verdict-settlement.test.ts` L237, `session-audit/tests/review/test_computed_verdict.py`
L79 and L100.

## 2. The layers around the board

| Layer | What the code does | Where | Status |
| --- | --- | --- | --- |
| Audit program | Runs a closure's CHECK lines, computes and records the verdict | `session_audit/review/audit_mode.py` L1-30; `manager_run/audits.py` L1-15 | **running** in `manager-audit`, every 120 s |
| Manager review | One model review per closure, recorded with `task_review` | `session_audit/manager_run/reviews.py` L1-8 | **running** |
| Manager posts | The pass's receipts and notes, posted by a program; a model is launched only for a wake by message, the reboot note and exits | `session_audit/manager_posts/__init__.py` L1-17 | **running** |
| Supervision pass | Per room, every 15 min: releases a departed worker's claim, compacts a big worker, ends a done worker, starts a fresh worker per task | `session_audit/supervision/__init__.py` L1-22; `lifecycle.py` L1-30 (`decide_lifecycle`, one pure decision); `selection.py` L1-11; `endings.py` L1-11 | **switched off** (0 rooms on, `room-supervision` OFF) |
| Compaction by the pass | Compacts a worker past the context threshold; never ends one on a clock | `session_audit/supervision/compaction.py` L1-14 | **switched off** with the pass; `pc_session_compact` by request runs through `session-verbs` (`session_audit/compact.py` L1-30, `compact_job.py` L1-8) |
| Hand-backs | Records a session that left an open task after posting only notes | `session_audit/supervision/handbacks.py` L1-14 | the record is written by the observer; the NEEDS YOU line needs the pass (**switched off**) |
| Lead | Answers questions tagged to a room's supervisor, and splits split-due tasks | `session_audit/lead/__init__.py` L1-15; `supervision/split_due.py` L1-23 | **switched off** (`leads` OFF); "the program's four leads shared it until board task 8e016f32 deleted them" (**retired**) |
| Worker start | One launch path: a detached window of tmux `main`, the account launcher, verified by record and process | `session_audit/worker_start.py` L1-30 | **running** for handoffs and revives; pass starts are off |
| Handoff | Posts the handoff and starts a fresh worker in the predecessor's tree | `session_audit/handoff.py` L1-30 | **running**; the headless `claude -p` handoff of 2026-10-22 to 2026-11-25 is **retired** by `a7ec199b` (L26-30) |
| Revive, restart, kill, exit | Session verbs on request | `session_audit/revive.py` L1-30 and siblings | **running** (`session-verbs` on) |
| Director digest | One read-only call: rooms, blocked and waiting tasks, errands, dispatch pulse, for the texted session | `tools/director-digest.ts` L1-15 | **running** as a tool, read only when asked |
| Operator digest | Each interval's closures, reopens, stalls and asks, posted in room coordination | `session_audit/operator_digest/__init__.py` L1-12; `tools/operator-digest.ts` L1-14 | **running** (`digests` on) |
| Context continuation | After compaction or a claim, re-reads the board and injects the operator's rulings first, then changed files, then each task | `packages/claude-hooks/session_brief/render.py` L1-11; `post-claim-brief.py` L1-15 | **running** (it opened this session's own continuation) |

**The tests that hold each layer.** The files below are under `packages/session-audit/tests/`
unless they name another package. Each was read at its case name and line at the pin, not run.

| Layer | Test file and case |
| --- | --- |
| Audit program | `review/test_audit_mode.py` L77 `test_the_program_writes_as_its_own_service_identity`; `manager_run/test_audits.py` L48 `test_each_audit_is_counted_by_the_line_it_printed` |
| Manager review | `manager_run/test_cut_short.py` L70 `test_code_review_precedes_verification_and_does_not_require_maintenance_artifacts` |
| Manager posts | `manager_posts/test_mode.py` L29 `test_pending_check_review_launches_judgment_and_quiet_pass_clears_the_artifact` |
| Supervision pass | `supervision/test_lifecycle_real.py` L234 `test_the_one_decision_never_restarts_a_task_inside_an_hour_or_keeps_an_idle_worker` |
| Compaction | `supervision/test_compaction.py` L36 `test_a_worker_past_the_threshold_holding_a_claim_is_compacted`; for the verb, `test_compact.py` L36 `test_an_idle_session_holding_a_claim_is_compacted_and_measured` |
| Hand-backs | `supervision/test_handbacks.py` L61 `test_handbacks_sql_reads_the_rooms_hand_backs_recorded_since_the_instant` |
| Lead | `lead/test_split.py` L77 `test_a_split_due_task_gets_one_fresh_pass_under_the_dated_supervisor_label`; `lead/test_run.py` L56 `test_a_room_owed_nothing_starts_nothing_and_says_how_much_it_read` |
| Worker start | `test_worker_start.py` L96 `test_a_start_that_registers_on_its_first_attempt_opens_one_window` |
| Handoff | `test_handoff.py` L135 `test_a_handed_over_task_starts_interactive_in_a_window_of_main` |
| Revive, restart, kill, exit | `revive/test_mode.py` L32 `test_revive_mode_exits_zero_only_when_revived` |
| Director digest | `taskboard-mcp/tests/tools/director-digest.test.ts` L102 ("says every section is empty on an empty board, and carries the same rooms table task_rooms prints") and L119 ("lists a blocked task, a waiting task, the errand and the queued job, from one call") |
| Operator digest | `operator_digest/test_post.py` L36 `test_the_window_is_the_interval_that_ended_at_the_last_boundary`; `taskboard-mcp/tests/tools/asks.test.ts` L206 ("answers a digest and runs the miss audit, posting on the standing task") |
| Context continuation | `packages/claude-hooks/session_brief_render.test.py`, the case at L97 ("over 100 shuffles of 9a983942's lines ... every line lands once"); `packages/claude-hooks/post-claim-brief.test.py`, the case at L138-139 ("a granted claim exits 0 with PostToolUse context, reading the task and its verdict") |

**Retired, with what replaced it:**
- **Model-written verdicts.** "Until 2026-10-04 an audit's verdict was a `claude -p` pass's
  judgement" (`session_audit/criterion_checks.py` L3-7). Since then the verdict is computed from
  CHECK lines (`audit_mode.py` L3-9). The operator: "we CANNOT trust an ai. if it is not enforced
  via code. it is not enforced at all."
- **Audit request tasks.** Until mig 941 every closure filed a request task in room `audit`. The
  closure is now the task's own landing row (`session_audit/review/audit_queue.py` L1-12).
- **The room review pass.** Retired by mig 945 (`session_audit/review/__init__.py` L1-12).
- **Ending workers on a clock.** The pass "once retired a worker past the threshold holding
  nothing, and a claimless worker silent past the register's idle window". The operator refused
  both: "no time based closur.e" (`supervision/compaction.py` L8-14).

**Proposed, not shipped** (`wiki/pages/plan-lean-coordination.md`, the execution roadmap
authoritative from 2026-11-25, L130-145):
- **Goals closed on criteria** (`354c820f`). The plan says goals as "open sentences, closed on no
  outstanding tasks" are to be retired, because "No goal can be verified today" (L291-310). Its
  stage table reads "Code written, not compiled" (L344-370).
- **A dispatcher that assigns by goal**, with start receipts and per-goal caps (M3, "not yet
  filed").
- **Questions routed to the goal's manager** (`647347aa`) in place of the room lead.
- **One active task per worker.** The plan's "Simplify" row; the board's rule is two
  (L291-310).

**What the plan measured** (L146-165, its own readings, not re-measured here):
- Supervisor and lead sessions fell from 1392 to 17 program labels in seven days, and model
  reviews per closure fell to 1.07.
- Outstanding project tasks rose from 240 to 460 ("**Worse**").
- Send-backs carrying only `evidence` stayed at 86%.
- Goals closed in the window: 0.

## 3. The single-process analogue for fairy

The board's useful ideas are records and rules, not sessions. Every row below is one owner in one
process with one writer, and no row needs a model.

| Board mechanism | Fairy analogue | Evidence it earns its place |
| --- | --- | --- |
| Goal with a bounded active count | **Objective**: at most a few active at once, each with a why. It closes on its own completion criteria, never on "nothing left to do" | `goals.ts` L1-20, `agent-goal.ts` L25; the plan's finding that goals closed on no outstanding work verify nothing (L291-310) |
| Task with acceptance criteria | **Attempt**: one activity toward an objective, carrying completion predicates over world state (dry, sheltered, holding the umbrella) | `closureAdmissionRefusal` `status.ts` L350-362 refuses a closure with an unmapped criterion |
| Claim with a lease | **One active intent per body channel**, with a deadline. A lapsed deadline ends the attempt with a reason; it never silently continues | `claimSetSql` L72-73, `errors.ts` L55-60 |
| Two claims per label | **One foreground activity plus at most one suspended one** to resume | `two-claims.ts` L49-72; the docstring's reason is room to finish one while the other waits |
| The status machine table | **A typed lifecycle with a legal-transitions table**: proposed, active, waiting, awaiting evidence, done, failed, abandoned. Done and failed are terminal | `types/agent-task.ts` L182-215 |
| Done lands in audit; a program computes the verdict | **The performer never declares completion.** A separate evaluator reads world state and decides, from the predicates alone | `closure-landing.ts` L37-39, `computed_verdict.py` L1-24; Tankpit's `completions.py` and OSRS's verified outcomes are the same rule |
| Typed send-back causes | **Failure and abandonment reasons from a closed list**, read by anti-repetition and by metrics | `send-backs.ts` L1-18 |
| Split due at three claims | **Attempt counting per objective.** After N failed attempts it is decomposed, deferred or dropped, never retried a fourth time as-is | `split-due.ts` L5-11, L44; OSRS ends a run on the same failure twice (`predecessor-osrs.md` § 5) |
| Waits released in the closing transaction | **Objectives waiting on conditions**, released by the event that satisfies them. An attempt not yet accepted releases nothing | `waiting.ts` L219-234, L275-285; `closure-release.ts` L15-17 |
| Append-only trail and a keyset cursor | **A typed event log** with a monotonic sequence. Memory consolidation and metrics each read from their own cursor and never re-read or skip | `events.ts` L1-30 |
| Rulings kept as rows, re-injected first | **Identity and personality as immutable records**, kept outside any summary. Consolidation summarizes episodes and never the identity | `session_brief/render.py` L1-11: rulings come first because they are "what a summary is measured to lose" |
| Decisions judged against rulings | **A consistency check** of a chosen objective against her stable traits, recorded with the choice | the `DECISION` / `HOLDS RULING` records |

**What does not transfer, and why:**
- **Sessions and their lifecycle** (ledger, tmux windows, launch, revive, restart, kill, account
  leases, handoff). Fairy is one process. Her analogue of a fresh worker is a fresh attempt with
  the objective's record, not a new mind.
- **An independent reviewer at runtime.** The board needs a second session because a model wrote
  the checks. Fairy's predicates are code, so they are reviewed once, by tests and seeded replay,
  not by a judge on every attempt.
- **Supervisors and leads as model passes.** The brief rules out "a swarm of LLMs". The board
  itself retired those layers (1392 to 17 labels) while its outstanding work still grew (240 to
  460), so a layer of watchers is not what buys completion.
- **Fleet checks, CI, commits, deploy waits, rooms, tenants, operator errands and SMS.** These are
  infrastructure of a software organization with no counterpart in her world.
- **Postgres locks and `SKIP LOCKED`.** A single writer in one process gives the same atomicity
  without them.
- **Counting distinct workers.** Fairy counts attempts, since there is only one of her.

**A caution from the board's own numbers.** Room fairy's audits were 48% partial or failed in
seven days, and the plan counted 0 goals closed. A lifecycle with many gates does not by itself
finish work. Fairy's objectives need completion criteria that are cheap to evaluate and true to
the world, or she will carry open objectives forever.

## 4. Unverified

- **The tests named on this page were read, not run** at the pin.
- **The table in § 1 maps each trail row to the code path that writes that kind of row.** No
  execution log of those calls was read, so which branch ran (for example a refusal before the
  successful done) is inferred from the code and the trail.
- **`passAudited` L405 and `reopenAudited` L477 were read at their signatures and the module
  docstring** (`verdicts.ts` L1-23), not line by line.
- **The supervision, lead, handoff, revive, compaction, digest and continuation modules in § 2
  were read at their module docstrings.** `lifecycle.py`, `selection.py`, `endings.py` and
  `handbacks.py` were not traced function by function. Their tests in § 2 were read at the case
  name and line only, so what each case asserts beyond its name is unread here.
- **The live state in § 0 is one reading** at 2026-11-27T22:16Z. Switches change; `task_rooms` is
  the source.
- **Every number in § 2 under "What the plan measured" is the plan page's own reading.** None was
  re-measured here.
- **Whether the analogue in § 3 is enough for fairy is a design claim, not a measurement.** The
  architecture task `88c71d62` and its evaluation plan decide it.
