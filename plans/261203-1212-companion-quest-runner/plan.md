---
title: "Knock Knock companion and Trust quest runners"
description: "Execute existing companion cards, verify their outcomes and identify the remaining gates for schedule-based Trust rank-up tasks."
status: in-progress
priority: P1
effort: 53h
branch: knock-trust-ben
tags: [feature, gameplay, navigation]
blockedBy: []
blocks: []
created: 2026-12-03
---

# Knock Knock companion and Trust quest runners

> Historical planning snapshot from commit `24918e0`, restored without its code or evidence files. Its implementation and test claims describe that historical branch, not current main. Unavailable references are labeled; revalidate all claims against the current checkout before implementation. The current continuation is the [Navigation resume plan](./navigation-resume-plan.md).

**Decision on 7 December 2026: GO_WITH_CHANGES.** Read-only discovery and verification can proceed. Before extending automatic actions, bind each input to its character, task occurrence and eligible stage. The highest-priority defect is a cold start on a reward screen: the current runner can click a claim or confirmation before discovering that it has no matching progress record. The requirements below describe the work still to do. Design audit r8 (historical reference unavailable on this branch) · Session handoff (historical reference unavailable on this branch)

## What runs today

| Entry | Input and execution | What counts as evidence |
|---|---|---|
| Companion card (Type B) | Quest-only opens Knock Knock from the ordinary world, reads Message rows top to bottom, verifies the pending card, follows its NPC and exits free companion mode. Maximum three quests per run by default. | A Done preview for the matching card is positive evidence. A newer message can hide that card. Finding Done and closing a local record are distinct outcomes. |
| Classic scheduled invitation (Type A) | The legacy flow assigns a time slot. The companion runner handles Type B. The legacy-to-companion connection remains blocked in phase 11. | Verify the scheduled appointment and its own end condition. A card result cannot establish that the schedule is clear. |
| Schedule-based Trust rank-up | A separate, default-off entry opens Inter-Knot from the ordinary world. It can navigate, hold to skip a verified story and handle a notice. Its code for rewards still needs the safety gates below. | Track task completion, the rank-up banner and receipt of the expected reward separately. Points gained during companion dialogue answer a different question. |

Quest-only and Trust modes are mutually exclusive. Neither entry calls legacy `Transport` or uses the remaining-invitations counter to establish success. Keep the existing Ben flow intact. A full Trust ring can prompt a read-only schedule lookup. Any future combined mode needs an explicit policy, a single input owner and a verified matching schedule task. Phase 11 only covers connecting the legacy invitation flow to companion execution. Entry routing (historical reference unavailable on this branch)

## Evidence at the audit checkpoint

| Case | What was verified | What remains open |
|---|---|---|
| Remiel, Until the Sea Turns Blue | The plugin reached free walk, exited and wrote `pending_verify`. A subsequent Message read confirmed Done. Live report (historical reference unavailable on this branch) | The plugin did not see a Trust toast on that run. |
| Nangong Yu, Tycoon and Feather Sun | Tycoon reached dialogue and exit confirmation through the plugin. The owner found the completed Tycoon card in conversation history and closed its record manually. Run `525add9c` closed Feather Sun from a visible Done row. Nangong run (historical reference unavailable on this branch) · Closure provenance (historical reference unavailable on this branch) | Tycoon is no longer awaiting a store edit. Automatic finalization after an interrupted exit still needs its own proof. |
| Lucia, Special-Supply Recipe | Run `316b5d09` read Done. The store had no Lucia record. Session handoff (historical reference unavailable on this branch) | End-to-end execution by the plugin. A catalog entry in `plist` is a loaded profile, not an executed occurrence. |
| Remiel, Legend Daily and Past of the Past | Manual observations cover story, notice and reward surfaces. Run `599edc8c` moved in the ordinary world but stopped short of the NPC. Run `339564c6` reached Schedule and saw no matching task in its viewport. Both Trust records were closed manually; Legend Daily's record originated from an older no-task scan. Manual rank-up (historical reference unavailable on this branch) · Past of the Past (historical reference unavailable on this branch) · Store history (historical reference unavailable on this branch) | Plugin execution from a fresh schedule entry through an identified reward receipt. Neither the five closed records nor the dry-run exit establish this. |

## Required changes before expanding automation

1. **Prove ownership before reward input.** An open card, reward panel, notice or popup alone supplies insufficient evidence. With no matching durable occurrence and eligible checkpoint, allow observation only. Bind the expected rank and freshly re-read row to the same character and task. Require a labeled receipt for that row. [Trust runner and negative cases](./phase-12-trust-schedule-task.md)
2. **Reconcile progress and interrupted actions.** Type B can start a new occurrence from fresh pending evidence after closure. Trust currently treats `COMPLETED`, `PENDING_VERIFY` and `CLOSED_DONE` as already completed on entry. Add read-only resolution of pending Trust work. Retain terminal history until a new schedule occurrence is independently established. A title containing “daily” or a change of clock is insufficient. Preserve prior intents across restarts and mode changes. [Progress contracts](./phase-02-quest-profiles-and-fixtures.md) · [Recovery](./phase-07-runlog-and-resume.md)
3. **Measure scan coverage.** A hidden Done card or an incomplete schedule scan yields an unknown outcome. Require positive tab identity, bounded traversal and verified end-of-list evidence before reporting absence. For a candidate, match row, selected detail and destination. Keep the lock on ambiguous history, a stalled scroll or an obscuring popup. [Message discovery](./phase-05-contact-card-invitation.md) · [Schedule discovery](./phase-12-trust-schedule-task.md)
4. **Make the result intelligible.** Record tab changes as navigation, distinguish an observed Done card from a store transition or conflict, and report results for the active mode. Preserve exact game strings and identifiers. Write new or revised repository prose, code comments, commits, PRs and issues in English. Settings already follow the OD language; verify additional user-visible surfaces individually. [App integration](./phase-08-app-integration.md)

## Phase index

| Phase | Depends on | Delivery and acceptance |
|---|---|---|
| [1. Baseline and evidence](./phase-01-baseline-and-evidence.md) | — | Offline baseline and redacted fixture manifest delivered. Some live frames are still missing. |
| [2. Profiles and contracts](./phase-02-quest-profiles-and-fixtures.md) | 1 | Bundled profiles, schema and progress store implemented. Review occurrence identity and unresolved evidence. |
| [3. Vision primitives](./phase-03-vision-primitives.md) | 1, 2 | Offline measurements and live-derived recognition fixes available. Moving-character heading still needs calibration. |
| [4. Navigator](./phase-04-navigator-state-machine.md) | 2, 3 | Type B approaches observed on Remiel and Nangong. Doors, elevation and optional camera behavior need additional evidence. |
| [5. Companion card entry](./phase-05-contact-card-invitation.md) | 2 | Implemented, including guarded Message switching. Initial Group, occluded tabs and hidden cards remain acceptance cases. |
| [6. Runner and confirmation](./phase-06-quest-runner-core.md) | 3, 4, 5 | Type B runs and offline Lucia replay available. Reconciliation must preserve ambiguous occurrences. |
| [7. Journal and recovery](./phase-07-runlog-and-resume.md) | 6 | Type B offline crash replay exists. Deliberate live interruptions and Trust intent recovery remain open. |
| [8. OD integration](./phase-08-app-integration.md) | 7 | Separate entries and settings localization implemented. Mode-specific summaries and input diagnostics need work. |
| [9. Live acceptance](./phase-09-live-verification.md) | 8 | Partial. Report coverage by character, task family and stage; keep manual closures visible. |
| [10. Profile import/export](./phase-10-profile-import-export.md) | 2, 8 | Deferred, optional. Bundled loading and a configuration flag do not implement file exchange. |
| [11. Legacy invitation connection](./phase-11-legacy-seam.md) | 8, legacy prerequisite | Blocked. Verify the legacy invitation fix and complete quest-only acceptance before connecting real graph edges. |
| [12. Trust rank-up tasks](./phase-12-trust-schedule-task.md) | 6, 8 | Runner, schema, OD entry, dry-run and offline tests exist. Live execution is partial. Reward ownership is the blocker. |

## Shared constraints and release evidence

- Keep game input behind `QuestPorts` with a fresh screen guard. Use bundled, validated JSON and observed preferred dialogue answers. Unknown choices, spending, mismatched actors and ambiguous screens stop the run. Keep the dedicated dialogue runner and its limits (80 clicks, 320 steps, 16 acknowledgement reads). No branch exploration or progress-reset UI in v1.
- Use camera-relative joystick pulses with measured minimap displacement. The accepted movement threshold is 3 px, with one bounded retry before escalation. Camera drag stays opt-in. A scripted target can move; stop at an unsupported floor transition. Use project-owned implementations and fixtures. Bagel movement research informs the design without importing its GPL source. Navigation contract (historical reference unavailable on this branch)
- Exit companion mode after the main steps and two stable free-walk observations. A Trust toast supplies additional evidence. Group C/D stops leave the game in place, record the reason and available redacted evidence, and send no further input. Refer to the reason-code table (historical reference unavailable on this branch) for the executable mapping.
- Keep the existing Type B pending window: an open execution lock blocks a repeated start. For a completed but unclosed lock, a real-run sequence difference of 0 or 1 yields `awaiting_done`, then `possible_prior_invite`. Dry-run and perception runs do not age the window. Expiry closure remains reserved until identity-bearing expiry evidence exists. Automatic Trust recurrence has no verified boundary.
- Preserve the offline regressions for 44 measured navigation pulses, Lucia and Nangong dialogue/exit, two consecutive quests, no-work and cap results, lock transitions, blocked clicks and crashes before/after input. Core budget remains 53 estimated implementation hours; optional exchange and legacy wiring were budgeted separately. Keep large raw data outside Git. Required tests use reviewed, redacted fixtures; identify any private-data skips in the result.
- Before declaring live acceptance, record the run ID, mode, starting surface, verified occurrence, inputs and final evidence. Obtain owner approval before game control, invitation expenditure or changes to live configuration. OD needs a restart to use changed code or YAML. The last recorded application suite result was 1,337 tests passed with six warnings at `03a8ece`. [Evidence checklist](./TODO-next-live-session.md) · Previous audit decisions (historical reference unavailable on this branch)

For implementation handoffs, use one phase and its contract at a time. Keep the 400k context ceiling and hand off by 300k. Prefer the fixture manifest, targeted source reads and summarized test output over full logs and raw screenshots.

For a new Type B character, the extension point remains the profile and its fixtures when the card, movement and dialogue use verified behavior. A new task family, unknown interaction or different completion signal needs a separate contract. The adaptive quest design (historical reference unavailable on this branch) owns prospective learning and discovery work.
