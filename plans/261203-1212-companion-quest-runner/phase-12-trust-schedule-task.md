---
title: "Phase 12: Trust schedule task"
status: in-progress
priority: P2
effort: 14h
dependencies: [6, 8]
---

# Phase 12: Trust schedule task

## Status and boundary

Partial and in progress. The Trust runner, profiles, app node, hold/notice
handling, and offline tests exist. Phase 12e has run partially: a live attempt
reached navigation but did not complete the task. End-to-end live acceptance is
pending. The runner remains **standalone**: it starts from a verified plain
world with `trust_task_enabled`, does not invite companions, does not call
`Transport`, and does not read `剩余邀约` (Remaining invitations). Phase 11 is
the separate legacy seam for a future one-pass mode.

Current executable owners are `trust_task.py` (historical reference unavailable on this branch),
`progress.py` (historical reference unavailable on this branch),
`screens.py` (historical reference unavailable on this branch),
`trust_ui.py` (historical reference unavailable on this branch), and the focused tests in
`test_quest_trust_task.py` (historical reference unavailable on this branch). The design
and evidence boundary is also recorded in
`audit-261207-quest-runner-design-r8.md` (historical reference unavailable on this branch)
and the live observation
`observation-261206-remiel-trust-past-of-past-video.md` (historical reference unavailable on this branch).

## Observed game contract

After a Trust task appears in Inter-Knot `日程` (Schedule), the runner may
identify the task, navigate to the NPC, handle the observed story/skip flow,
and inspect the Trust reward card. This is not Type A: it has no
`加入日程` (Add to schedule), time-slot selection, or `查看日程` (View
schedule) step. It must not claim a reward or mark the task complete merely
because a generic banner, missing row, or unrelated popup was observed.

The observed path includes `绳网` (Inter-Knot), `前往` (Go to), `跳过剧情`
(Skip story), `信赖奖励` (Trust rewards), `[领取]` (Claim), and `获得`
(Received). These are recognition strings, not permission to click without a
verified screen and selected task.

## Evidence classes

Keep four facts separate in the persisted result and every report:

1. **Task completion:** the selected schedule occurrence reached its verified
   end state.
2. **Rank-up:** a task-bound rank-up signal was observed after that occurrence;
   a points toast, generic Trust toast, or unrelated banner is insufficient.
3. **Reward availability/receipt:** the expected reward row was eligible and,
   after the bounded claim flow, is observed as received/claimed. A missing row
   is not receipt evidence.
4. **Owner confirmation:** a human or later read-only reconciliation may close
   an inconclusive record. This is distinct from plugin-generated evidence.

`COMPLETED` requires the task-bound evidence contract. Otherwise the store
remains `PENDING_VERIFY`; a later generic Trust screen must not silently turn
that state into terminal success.

## BLOCKER: cold-start reward safety

Before any reward or notice input, a fresh run must bind all of the following to
the same persisted occurrence:

- character identity;
- selected schedule task and occurrence;
- eligible reward stage and expected reward row; and
- current frame's popup/screen identity.

If a run starts on `CARD`, `TRUST_REWARDS`, `REWARD_POPUP`, or `NOTICE_POPUP` without
that binding, it sends **zero input** and stops for reconciliation. An absent or
ambiguous reward label disables automatic claiming. Re-observe and revalidate
the exact row on the frame used for every claim. This is a release blocker
before automatic reward actions on a new task. The current reward-entry shortcut
in `trust_task.py` (historical reference unavailable on this branch) is evidence of
the gap, not an accepted behavior.

Required offline cases: fresh card/reward screen with no lock, a lock for another
character/task, missing reward label, row changed between observation and input,
and an unexpected notice popup. Each case must produce zero input.

## HIGH: rank-up, receipt, and reconciliation

- Record rank-up only from a signal bound to the selected task occurrence.
  Separate `task_completed`, `rank_up_seen`, `reward_available`,
  `reward_received`, and `owner_confirmed` in evidence and summary.
- A missing row, `not_done` row, unrelated claimed row, points toast, or generic
  Trust toast cannot prove receipt or completion.
- If direct evidence is incomplete, persist `PENDING_VERIFY` with the occurrence
  and last safe stage. Provide a read-only reconciliation path that re-reads the
  full schedule and selected task details, then the character's reward row,
  without sending input until identity and row eligibility are revalidated.
  Read-only reconciliation must never claim, confirm, or acknowledge a reward.
  It may move a record to `CLOSED_DONE` only when already-observed evidence is
  sufficient; otherwise it remains pending and reports the missing fact.
- A visible Done/closed list item, a completed progress record, a reward receipt,
  and owner confirmation remain distinct fields. The current single `completed`
  decision is not the acceptance contract.

## HIGH: full schedule scan and selected-task identity

Selecting the `日程` (Schedule) tab is not a full schedule scan. The runner
must:

1. establish the tab identity and active filter, including `全部` (All) versus
   `代理人` (Agents);
2. scan the complete list with bounded scrolling, overlapping pages, and a
   stable page/filter fingerprint;
3. distinguish `none` from `scan_incomplete`, stalled scrolling, an unknown
   filter, and a viewport-limited result;
4. bind exactly one task by character, title, objective, and occurrence; and
5. revalidate that selection on the schedule detail pane, map `前往` (Go to)
   screen, and the frame used for each consequential action.

Two matching rows, a truncated name, a title-only match, or an objective from a
different task is ambiguous and must stop with no further input. Before
`前往` (Go to), the selected title and objective must agree on both schedule
and map. A hidden companion card is accepted only when the correct conversation
and an occurrence-bound completion marker agree; a latest-message preview, a
missing preview, or a clock/day change is not enough.

## HIGH: occurrence identity, atomicity, crash safety, and replay prevention

The current persisted key is `character_id|event_id`; that key is not by itself
a sufficient forever-terminal identity when the game may show a later
occurrence. The proposed occurrence contract adds character, stable task
identity, selected title/objective, and schedule evidence that distinguishes
this occurrence from a previous one. Do not describe the proposed occurrence
identity as if it were already present in the current store.
The title, a date/clock change, or a missing preview alone cannot reopen a
terminal record. Keep the terminal record until an independently verified new
schedule occurrence exists; only then create a new occurrence record. This is
separate from Type B's repeatable-card policy.

Record the occurrence before any consequential input, and make creation of the
occurrence record atomic. Persist the run mode and occurrence in each intent.
On restart, reconcile unresolved side effects before dispatching input. A crash
after a click but before acknowledgement, between progress writes, after a
popup appears, or while changing mode must not replay navigation, skip, claim,
confirm, or close actions. Preserve established evidence when a stale write is
ignored and log the persisted checkpoint that won.

The existing progress store provides atomic temporary-file replacement for one
file and a monotonic Trust stage guard; it does not prove an atomic transaction
across runlog, progress, and game input. Add focused crash/restart tests for
those boundaries and keep Type B transitions separate from Trust transitions.

## Observed hold and notice state versus live pending

The 2026-12-06 observation establishes that `跳过剧情` (Skip story) is a
press-and-hold on the top-right pill: while held it reads `跳过` (Skip); at rest
it reads `菜单` (Menu). A single-tap `菜单` behavior is unverified. The same
observation saw a notice popup stating that Remiel could promote the video store,
with one `确认` (Confirm) button. The runner has hold/notice code and offline
tests, but this observation is not live acceptance of the plugin. The live path
must prove the hold, correct-task popup identity, bounded notice acknowledgement,
and post-notice state before reward handling. Keep the observation report as
evidence; do not rewrite it as a completed run.

## Standalone execution contract

The intended standalone entry requires a verified plain-world screen, the
feature flag, and a selected profile. It may open the schedule through the
observed HUD route or pause-menu route, but must stop if neither route reaches a
structurally identified schedule. The current reward/card shortcut is an
implementation exception that is subject to the BLOCKER above, not the
standalone entry contract. It must never infer a task from the reward card
alone, resume into a consequential popup without the cold-start binding above,
or silently join the legacy invitation chain.

## Work packages

1. **12a — fixtures and screen identity:** retain the six new screen classes;
   add full-scan/filter/popup/row-change fixtures and test positive and negative
   identity.
2. **12b — runner safety:** enforce zero-input cold starts, selected-task
   revalidation, task-bound rank-up, bounded hold/notice handling, and no-repeat
   claims.
3. **12c — occurrence and progress:** define occurrence fields, atomic record
   creation, legal Trust transitions, stale-write preservation, and
   `PENDING_VERIFY` reconciliation without changing Type B behavior.
4. **12d — dry run:** exercise every live-presented screen with
   `quest_dry_run`; record decisions and no-input proof. The current dry-run
   path returns before screen observation, so it cannot satisfy this acceptance
   item unchanged; add the observation-only coverage before claiming it.
5. **12e — live:** the partial attempt is recorded, but acceptance remains open.
   The next run requires a fresh, currently available occurrence. The observed
   Remiel `过去的过去` (Past of the Past) task was closed manually and may not
   recur, so its old observation cannot be reused as a live completion claim.
   After the offline gates pass, run an available occurrence with the owner
   present, then consider other characters only as separately authorized
   profiles. Capture schedule, selected detail, map, navigation, story hold,
   notice, rank-up, reward row, receipt, and final state evidence.

## Verification

Run the focused Trust screen/runner tests, then the full repository tests and
strict plugin validation using the repository's existing commands. Review
`git diff --check`. For live evidence, use the OD GUI, record the run id and
redacted JSONL/screens, and report separately:

- complete schedule coverage and active filter;
- selected task title/objective/occurrence binding;
- task completion, rank-up, reward availability, reward receipt, and owner
  confirmation;
- persisted state before and after every interruption boundary;
- actual hold and notice behavior versus offline implementation;
- `COMPLETED`, `PENDING_VERIFY`, `CLOSED_DONE`, and owner-confirmed outcomes.

## Success criteria

- [ ] Six screen classes and the full schedule/filter scan are verified without
      false `none` results.
- [ ] All cold-start reward/notice cases send zero input until bound.
- [ ] A new occurrence cannot reuse a prior terminal record, and a crash or
      stale write cannot cause a replay.
- [ ] Task completion, task-bound rank-up, reward receipt, and owner
      confirmation are separate evidence fields.
- [ ] Pending runs have an explicit read-only reconciliation path and remain
      `PENDING_VERIFY` when evidence is insufficient.
- [ ] Remiel's standalone task completes through the plugin on the live game,
      with redacted proof of schedule identity, hold/notice state, rank-up,
      reward row, receipt, and final task state.
- [ ] Documentation distinguishes implemented/offline, observed-live, and live
      acceptance; no one-pass claim is made before Phase 11.
