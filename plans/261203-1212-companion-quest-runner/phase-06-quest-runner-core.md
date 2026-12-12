---
title: "Phase 6: Quest runner core"
status: in-progress
priority: P1
effort: 4h
dependencies: [3, 4, 5]
---

# Phase 6: Quest runner core

## Goal

Join invitation, arrival, approach, dialogue, free-walk, and exit into a
pure-logic runner over `QuestPorts`. The runner owns the quest state machine,
dialogue loop, multi-quest loop, offline replay, and `confirm_contacts`.
`app.py` and detailed writer/resume behavior remain outside this phase.

## Current evidence and required boundary

- `knock_knock_mac/quest/runner.py`, `dialogue_runner.py`, and the replay tests
  exist. Offline replay covers Nangong Yu and Lucia paths and Type B state
  transitions; live evidence confirms part of Nangong Yu, while a Tycoon lock
  was closed manually and Lucia's Done card does not prove a complete Lucia run.
- The runner is already standalone in the sense that its decisions use
  `QuestPorts`, profiles, and the progress store rather than `app.py` or
  `Transport`. Phase 8 supplies the OD adapter. The required standalone test
  must still prove that no app/controller path can bypass the port gate.
- Completion, pending verification, Done observation, and lock closure are
  separate lifecycle events. A Trust toast is supporting evidence only; it is
  not by itself proof of quest completion or reward receipt.
- A repeated card is a new occurrence only after a verified pending card and a
  distinct occurrence marker. A title, a clock/date change, a missing preview,
  or an old Done card is not sufficient. Keep a terminal Trust record until an
  independently verified new schedule occurrence exists; the Type B card path
  may start a new occurrence after closure.

## Design constraints

- Do not wrap `EncounterRunner`. Keep `quest/dialogue_runner.py` in the
  observe -> decide -> act -> acknowledge pattern.
- Every input from runner, dialogue, invitation, navigation, and exit goes
  through `gated_click` or the single joystick port. The runner must fail
  closed on group/popup/unknown observations and on ambiguous contact or
  history evidence.
- Keep all thresholds from the accepted design: `max_clicks=80`,
  `max_steps=320`, 80 navigation pulses / 1500 seconds per run, 90 seconds
  for invitation/exit loading, 15 seconds for the post-dialogue tracker, and
  45 minutes for the entire run. Exceeding them returns the named timeout or
  `max_steps` reason.
- The runner is logic-only and can be exercised without OD, PlayCover, or a
  live game. Evidence from that mode is offline evidence, not live acceptance.

## Context: read / do not read

Read the Phase 2–5 contracts; `trust/encounter_runner.py:99-212`; the
`knock_knock_mac/quest/` modules; replay fixtures and their manifests; and the
phase-06 report. Do not read or modify the full `app.py`, unrelated Trust tests,
or untracked captures.

## Files

- Create or revise: `knock_knock_mac/quest/runner.py` and
  `knock_knock_mac/quest/dialogue_runner.py`.
- Create or revise: `tests/test_quest_runner.py` and
  `tests/test_quest_replay.py`.

## Tasks

1. Implement the one-quest states
   `INVITE -> ARRIVAL -> APPROACH_1 -> OPENING -> APPROACH_2 -> MAIN ->
   FREE_WALK -> EXIT -> DONE`. Each state must require a matching
   `QuestScreen`, tracker, and non-obscured overlay.
2. In `OPENING`/`MAIN`, accept only profile answers. Use
   `max_clicks=80` and `max_steps=320`; an unknown screen stops with novelty,
   an unacknowledged click is not retried, and a dialogue choice cannot be
   inferred from unrelated text. The Nangong Yu `dialogue_log.jsonl` replay is
   synthetic and must remain labelled as such.
3. When `ARROWS` is stable, click `(1577,803)` once through the gate. If
   dialogue does not follow, return `interact_no_effect`.
4. Define dialogue completion as a checkpoint with `main_done=true` (every
   required MAIN step has a result) plus `WORLD_FREE` stable for two frames.
   Missing checkpoint or owner identity is `companion_unknown`; `trust_seen`
   is supporting evidence only.
5. Exit with three bounded, acknowledged clicks. Confirm only
   `是否结束与<name>的同行邀约？` with a profile full name and no consume
   keyword. A mismatch returns `STOP('exit_name_mismatch')` without clicking
   Cancel. A resumed `WORLD_FREE` must validate both the checkpoint and the
   exit name before exiting.
6. After exit, record `completed` only from the task-bound completion evidence.
   If the required evidence is not observed, record `pending_verify` and
   `trust_not_observed` as appropriate. Later contact confirmation may close a
   matching occurrence. `close_expired`/`closed_expired` remain reserved in v1
   until an `已过期` (Expired) fixture exists.
7. For the multi-quest loop, read contacts top-to-bottom after each exit. Call
   `begin_real_run(run_id)` exactly once after the first real contact read;
   never from `invite.py` or `confirm_contacts`. Map rows to profiles by
   normalized name and card title, then enforce the occurrence and lock rules:
   `COMPLETED`/`PENDING_VERIFY` without closure may await one run, then stop as
   `possible_prior_invite`; `INVITE_UNCONFIRMED`/`IN_PROGRESS` stops; a closed
   record permits a newly verified occurrence; no profile is
   `skipped_no_profile`. Preserve `observed_done` versus `already_completed`
   and do not make a new record merely because a Done preview exists.
8. Resume by screen only with a matching last checkpoint and owner. Loading is
   bounded; companion world proceeds to interaction; dialogue/choice/intertitle
   continues only for an `OPENING`/`MAIN` checkpoint or matching speaker;
   otherwise return `dialogue_owner_unknown`. Toast overlays are waited on for
   at most 10 seconds. `EXIT_PANEL`/`EXIT_CONFIRM` complete the exit; unknown
   screens stop. Phase 7 decides whether an unresolved input may be resumed.
9. Implement `confirm_contacts(ports, store, profiles) -> ConfirmSummary` as a
   pure, read-first operation. It may close only a verified occurrence and
   must never click a task. The Phase 8 confirm node is its only app owner.
10. Keep replay fixtures for Lucia and Nangong Yu, two consecutive tasks, and
    an exhausted card list. Add standalone tests that use fake `QuestPorts`
    and assert zero calls when a group, popup, unknown overlay, or ambiguous
    identity is observed.

## Verification

Existing offline tests cover the state machine, replay, lock states, and AST
checks for direct `ports.click`. Retain checks for
`pending_verify -> CLOSED_DONE`, `CLOSED_EXPIRED`, `awaiting_done`,
`already_completed`, `no_pending_card`, and `max_quests_reached`.

Required additions before acceptance:

- four wrong-task Trust/reward guard cases (no task lock, different character,
  missing reward label, and row changed between frames), each with zero input;
- partial/truncated contact history and repeated-title fixtures proving
  bounded occurrence matching rather than date/preview heuristics;
- crash/restart at each lifecycle boundary and across a mode change, including
  Type B checkpoint transitions; stale writes must not erase established
  evidence;
- choice, other companion, click-ack, tracker-change, consume-dialogue, and
  corrupt-progress negative cases;
- `pytest -q tests/test_quest_runner.py tests/test_quest_replay.py`, then
  `pytest -q tests`, and `python scripts/validate_plugin.py --repo . --strict`.

## Acceptance

- [ ] Offline replay reaches companion exit for both characters and two
  consecutive tasks; the live Nangong evidence is partial and Lucia remains
  unaccepted until a full plugin run is captured.
- [ ] The runner is standalone, has one input owner, and sends zero input on
  group/popup/unknown/ambiguous evidence.
- [ ] Completion, verification, closure, and occurrence lifecycle states are
  distinct and durable.
- [ ] `confirm_contacts` has unit coverage and never clicks a task.
