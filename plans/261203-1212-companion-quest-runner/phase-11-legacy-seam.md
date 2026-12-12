---
title: "Phase 11: Legacy seam wiring"
status: blocked
priority: P2
effort: 4h
dependencies: [8]
---

# Phase 11: Legacy seam wiring

## Status and blocker

Blocked. The prerequisite is an owner-approved fix and merge of the legacy
invitation path around `挑选代理人` (Pick agent) → `点击邀约` (Click invite).
The current app has a real quest-only entry and Trust node, but the legacy seam
has not been accepted. Do not infer readiness from the presence of
`trust_task_run_node` or from mocked chain tests.

The phase is not required for quest-only or standalone Trust-schedule runs. It
is required for the one-pass mode, whose owning boundaries are
[`app.py`](../../knock_knock_mac/app.py), `chain.py` (historical reference unavailable on this branch),
and the legacy invitation implementation. The audit and current seam evidence
are summarized in
`audit-261207-quest-runner-design-r8.md` (historical reference unavailable on this branch).

## Goal

After the invitation prerequisite is merged, connect the existing legacy flow
to the companion runner without changing its behavior when the feature flag is
off. The one-pass graph must be:

`legacy cleanup/invitation` → `转同行` (To companion) → `同行-运行`
(Companion-run) → **normal completion only** → `同行-确认`
(Companion-confirm) → `结束` (End).

Every group-C or group-D stop, including a stop in confirmation, goes to
`同行-停止` (Companion-stop): no screenshot-click, joystick, retry, or End
transition. This is the already-accepted stop-chain contract in Phase 8, not a
new implementation choice.

## Scope and constraints

- Keep the legacy flow and its `Transport`/`剩余邀约` (Remaining invitations)
  behavior unchanged. The quest-only and standalone Trust paths remain
  independent and do not acquire those dependencies.
- `invite.open_contacts()` must accept the seam's actual starting screens
  (`CONTACT_LIST`/`CARD`) as well as the existing world entry, with screen
  identity checked before any input.
- Remove the temporary quest-only edge in the same change that installs the
  real seam. Do not leave two meanings for `quest_runner_enabled` in the final
  graph.
- Write legacy observations through the separate best-effort
  `legacy_runs/<run_id>.jsonl` writer. Log the selected row, invitation input,
  and acknowledgement with `flow=legacy_invite`; I/O failure warns and never
  changes legacy status or retry. Quest resume reads only `quest_runs/` and
  `flow=quest`.
- A quest result may reference `legacy_run_id` for correlation, but no writer
  becomes a shared transaction. Single-file atomicity is not a claim of
  atomicity across legacy log, quest log, and progress state.

## Tasks

1. Confirm the owner-approved legacy fix and merge boundary; otherwise leave the
   phase blocked.
2. Update the real node graph according to the accepted Phase 8 seam and remove
   the temporary quest-only edge in the same change.
3. Permit the seam's actual starting screen in `open_contacts()` with the same
   fail-closed guards as the standalone path.
4. Add one best-effort legacy log event at each invitation boundary without
   changing node shape, status, or retry semantics.
5. Test the real graph with the flag on and off, the stop chain for every
   group-C/D result, and a read-only/unwritable legacy log directory. The latter
   must prove that legacy actions do not change when logging fails.

## Verification

- Run the real node-chain tests, including
  `test_quest_only_entry_removed_when_seam_wired` and
  `test_quest_stop_chain_sends_no_input` on the post-seam graph.
- Run the repository test suite and strict plugin validation using the
  repository's existing commands.
- Review the diff for one input owner, one dispatcher, separate `flow` values,
  and no new dependency from standalone Trust to legacy invitations.
- Do not run a real invitation without owner approval; do not commit, push, or
  bump the plugin version as part of this phase.

## Success criteria

- [ ] The owner prerequisite is merged and recorded as satisfied.
- [ ] One-pass reaches the companion runner only through the real seam.
- [ ] Normal completion reaches read-only confirmation; every C/D result stops
      without further input or End.
- [ ] Legacy logging is isolated, best-effort, and behavior-neutral on I/O
      failure.
- [ ] Quest-only and standalone Trust behavior remain independently testable.
