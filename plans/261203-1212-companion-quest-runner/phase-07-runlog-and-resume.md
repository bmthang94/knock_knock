---
title: "Phase 7: Runlog and resume"
status: in-progress
priority: P1
effort: 2h
dependencies: [6]
---

# Phase 7: Runlog and resume

## Goal

Provide durable `quest/runlog.py` writer, reader, and resume decisions for the
Phase 6 runner. Every consequential input is recorded before dispatch, a
restart reconciles unresolved side effects without duplicate input, and the
log preserves enough identity to distinguish quest, Trust, navigation, and
confirmation work.

## Current evidence and required boundary

- `runlog.py` and `tests/test_quest_runlog.py` already provide JSONL writing,
  flush/fsync, masked stop frames, corrupt-tail handling, quest-only source
  selection, and an offline crash matrix. This is offline evidence; live
  interruption at an input/ack boundary and the Trust path remain open.
- Current resume selection is deliberately scoped to `quest_runs/` and
  `flow=quest`. Trust runs are currently launched separately and do not call
  `plan_resume`. That separation must remain explicit: a Trust log must never
  be adopted as a quest checkpoint, and a quest log must never resume a Trust
  action.
- Atomic file replacement protects an individual progress-file write, but does
  not make a multi-step workflow transactional. A crash between `mark_pending`
  and `mark_in_progress`, after a click and before semantic acknowledgement,
  or during a mode change must preserve the established evidence and stop
  safely when identity is not provable.
- Type B checkpoints need their own legal transition rules. Do not apply the
  Trust stage order to Type B state, and do not let a stale Type B write replace
  a newer checkpoint. The persisted mode, character, event, card title, and
  verified occurrence must travel with each intent and checkpoint.

## Design constraints

- `quest_runs/<run_id>.jsonl` is append-only JSONL with `ensure_ascii=False`;
  each line is flushed and fsynced. `flow`, `mode`, `run_id`, sequence, and
  occurrence identity are mandatory for actionable records.
- Intent is written and fsynced before click or joystick dispatch. A failed
  intent write returns `runlog_unwritable` and sends no input. A result follows
  an acknowledgement, state transition, or run end; raw screen change is not
  semantic proof of completion.
- Keep quest and legacy logs separate. Legacy writers belong to Phase 11;
  resume never scans `legacy_runs/`. Trust summaries must not be folded into a
  quest summary or counted as invitations.
- Navigation must be logged as navigation. In particular,
  `switch_message_tab` is not an invitation intent. Log contact observation
  results separately: `observed_done`, `closed`, `already_closed`, `no_record`,
  and `close_conflict`.
- Stop-frame images are UID-masked in `(1380,1010)-(1920,1080)`. Logs and
  fixtures must not retain raw UID/OCR outside the approved data store.

## Context: read / do not read

Read the Phase 2 and 6 contracts, `quest/runner.py`, `quest/runlog.py`,
`quest/progress.py`, the quest runlog fixtures, and the phase-07 report. Do not
modify `app.py`, configuration, invitation, dialogue, guard, progress, or
error modules in this phase.

## Files

- Modify: `knock_knock_mac/quest/runlog.py`.
- Create or revise: `tests/test_quest_runlog.py`.

## Tasks

1. Keep `quest_runs/<run_id>.jsonl` write-before semantics. Record `run_start`,
   `intent`, `result`, `state`, `checkpoint`, `quest_outcome`,
   `resume_decision`, and `run_result` with `flow`, `mode`, and occurrence
   identity. A broken final JSON line is a corrupt tail, not permission to
   send a duplicate input. `summarize(path)` remains read-only and tolerates a
   corrupt tail.
2. Preserve the public writer/reader contract: `RunLogWriter`, `RunRead`,
   `quest_runs_dir`, `quest_run_path`, `find_resume_source`, `summarize`, UID
   masking, pruning, `QuestRunLog`, `plan_resume`, and `run_logged`. Validate
   `run_id` and never read `legacy_runs/` while selecting quest resume.
3. Make `wrap_ports` the single dispatch boundary, including invitation,
   dialogue, navigation, joystick, exit, and confirm inputs. Classify intent
   from the frame and label; log the intent before dispatch and the result only
   after an acknowledgement or run end. If the writer fails, close and fail
   closed.
4. Keep the resume table: joystick pulse remeasures; `ADVANCE` reobserves;
   an unchanged choice is `unacknowledged_click`, while a uniquely matched
   anchor may add a checkpoint; an invite/confirm invite requires matching
   `WORLD_COMPANION` and tracker owner before `mark_in_progress`; interaction
   resumes only in matching dialogue/choice/intertitle; exit confirmation on
   the same confirmation screen is unacknowledged, while loading/plain world
   follows the runner's exit rule. Unknown identity or screen stops.
5. Before any resume input, reconcile unresolved effects against the progress
   store and the last checkpoint. A missing lock, closed lock, incompatible
   `main_done`, invalid mode, mismatched occurrence, progress load error, or
   stale checkpoint returns `progress_unreadable`/`possible_prior_invite` as
   appropriate. Never resume across quest/Trust modes or adopt a Type B
   checkpoint as a Trust stage.
6. On restart, scan unresolved sources by explicit mode and occurrence rather
   than only taking the newest file. Preserve evidence when a stale write is
   ignored and log that decision. A completed `run_result` is not resumable;
   an unfinished file with a write-before intent remains subject to the resume
   table.
7. Always write a final `RunResult`; if logging fails, surface
   `runlog_unwritable`. For a final C/D result, retain only the masked stop
   frame needed for diagnosis.

## Verification

Existing offline coverage includes writer/fsync failures, reads and summaries,
`legacy_runs/` exclusion, pruning/masking, corrupt-tail handling, resume cases
1–6, and a 19-click crash matrix. Preserve the existing tests and the
`PENDING_EMITTERS` check.

Required additions before acceptance:

- crash before intent, after intent/before input, after input/before raw ack,
  after raw ack/before semantic checkpoint, and after each lock transition;
- restart with the latest file complete but an older unresolved file, with
  quest and Trust files interleaved, and with a mode change between runs;
- Type B checkpoint forward/stale/reordered writes independent of
  `TRUST_STAGE_ORDER`;
- navigation-tab intent versus invitation intent, and separate observed/closed
  contact outcomes;
- `pytest -q tests/test_quest_runlog.py`, then `pytest -q tests`, and
  `python scripts/validate_plugin.py --repo . --strict`.

## Acceptance

- [ ] Offline crash/restart tests prove no duplicate input and preserve
  established evidence; live interruption remains unaccepted.
- [ ] Quest and Trust restart paths are mode-safe, Type B checkpoints are
  monotonic under their own rules, and no cross-mode resume is possible.
- [ ] Durable logs distinguish navigation, invitation, lifecycle, and contact
  outcomes, with UID-masked diagnostics only.
