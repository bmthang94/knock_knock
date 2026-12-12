---
title: "Phase 9: Live verification"
status: in-progress
priority: P2
effort: 4h
dependencies: [8]
---

# Phase 9: Live verification

## Status and outcome

Partial. The quest-only path has live evidence for Remiel Type B and Nangong
Type B, and a Lucia card has been read from the list. The implementation and
tests exist, but the phase is not accepted:
perception, cold-start safety, intentional interruption, full Lucia execution,
and the legacy one-pass flow still lack the required evidence. The Trust runner has reached schedule discovery and navigation in separate live
attempts. End-to-end acceptance still depends on the Phase 12 gates.

Evidence and scope are recorded in
`audit-261207-quest-runner-design-r8.md` (historical reference unavailable on this branch),
[`TODO-next-live-session.md`](./TODO-next-live-session.md), and the live
verification reports under `plans/reports/` (historical reference unavailable on this branch). Keep observations
there; this phase owns the acceptance route, not a second inventory of live
state.

## Goal

Verify the quest runner through the OD GUI while keeping two execution modes
separate:

- **Quest-only:** enter with an existing `[待办]` (To-do) card, independent of the
  legacy invitation flow. It does not call `Transport` or read
  `剩余邀约` (Remaining invitations).
- **One-pass:** legacy cleanup and invitations, then companion quests and the
  final read-only confirmation. This is blocked until the Phase 11 seam and
  invitation precondition are complete.

The quest-only boundary is owned by [`app.py`](../../knock_knock_mac/app.py)
and `chain.py` (historical reference unavailable on this branch); this phase supplies
live evidence and does not redefine those contracts.

## Safety and authorization

- Ask the owner before spending an invitation or running any game action, as
  required by the repository-local operating rules.
- Drive a real plugin run through the OD GUI (`orca computer`). The `zzz_od`
  MCP can provide screenshots and OCR but does not load third-party plugins;
  its virtual-input actions are not evidence of a plugin run.
- Every game input must be on the approved run list. Stop on an unexpected
  screen, popup, ambiguous card, or unverified transition. Preserve UID-redacted
  screenshots and logs only.
- A dry run or perception probe sends no input and does not advance the real-run
  sequence used by progress locks.

## Evidence already available

- Remiel and Nangong Type B have plugin/live evidence; Lucia has a list-read
  observation but not a complete plugin run. See the phase matrix in
  `audit-261207-quest-runner-design-r8.md` (historical reference unavailable on this branch).
- Quest progress writes are atomic at the single-file level in
  `progress.py` (historical reference unavailable on this branch), while runlog writes
  are owned by `runlog.py` (historical reference unavailable on this branch). This does
  not prove recovery across a click and multiple progress writes; that remains
  a live acceptance item.
- Trust hold/notice handling exists in
  `trust_task.py` (historical reference unavailable on this branch), but the observed
  hold behavior and notice popup are not yet accepted as an end-to-end live
  result. A live observation is not a completion receipt.

## Execution and evidence steps

1. Read the current checklist in
   [`TODO-next-live-session.md`](./TODO-next-live-session.md), confirm the
   owner-approved action list, and record the selected profile and mode.
2. Run `perception-live` with the owner driving the world. Record minimap
   shift, heading, marker, focus, and window-focus evidence separately from a
   plugin run.
3. Run `quest_dry_run` on each owner-presented screen (contact/card, invite
   dialog, companion world, dialogue, choice, free walk, and exit panel).
   Compare the first decision with the visible screen and stop on any mismatch.
4. For a quest-only run, require a visible matching `[待办]` (To-do) card and the
   quest-only configuration. Run one character per round, at most the configured
   quest limit, and capture the approved checkpoints: card/invite, focus,
   interaction, dialogue/choice, Trust signal, exit, and final world/list.
5. For an intentional interruption, stop only at a safe owner-approved point;
   then restart and compare the persisted `quest_runs/<run_id>.jsonl`, progress
   record, and `resume_decision`. Do not interrupt at a consequential click.
6. Run the one-pass sequence only after Phase 11 is unblocked and accepted:
   cleanup → invitations → companion runner → read-only confirmation. Record
   `observed_done`, `pending_verify`, `awaiting_done`, and
   `skipped_no_profile` separately.
7. Record negative results with their scope: `not_visible` or
   `scan_incomplete` is not `none`; a viewport-limited list or message preview
   cannot prove absence. Keep an unresolved lock rather than infer completion.
8. Add a fixture and a focused test only when a novel screen or choice is
   supported by a redacted observation. Run the narrow tests, the plugin
   validator, and `git diff --check`; no commit or push is part of this phase.

## Verification

Each report must include the mode, selected profile/task, configuration flags,
run id, input counts, state transitions, stop code, `resume_decision`, and
redacted checkpoint evidence. The report must distinguish:

- perception-only, dry-run, quest-only, one-pass, and Trust-schedule evidence;
- implementation/offline test evidence versus live acceptance;
- a visible Done card, a persisted completed record, a received reward, and an
  owner-confirmed result.

Use the owning commands and tests referenced by the repository rather than
copying command inventories here. The phase is accepted only when every
approved click is bounded, no replay occurs after interruption, and the
success criteria below have evidence.

## Success criteria

- [ ] `perception-live` has a separate redacted report.
- [ ] At least one quest-only card completes through the plugin, or the report
      records a concrete blocker and the exact missing evidence.
- [ ] Cold-start and interruption checks show no duplicate invitation,
      navigation, claim, or confirmation input.
- [ ] A one-pass run is accepted only after Phase 11; otherwise the report says
      it is pending that prerequisite rather than failing it silently.
- [ ] Trust-schedule live acceptance is not claimed until Phase 12's BLOCKER and
      HIGH gates, occurrence binding, and reconciliation rules are satisfied.
