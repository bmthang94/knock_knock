---
title: "Phase 8: App integration"
status: in-progress
priority: P1
effort: 6h
dependencies: [7]
---

# Phase 8: App integration

## Goal

Connect the pure Phase 6/7 runner to `knock_knock_mac` through a fail-closed
adapter: quest nodes, configuration, `QuestPorts`, dry-run/probe modes, and
node-chain tests. Keep a clear seam for a future legacy one-shot connection;
do not claim that seam is live until Phase 11 conditions are met.

## Current evidence and required boundary

- Quest-only nodes, the adapter, settings fields, guard tests, and OD node-chain
  tests are present. `app.py` has quest-only entry at
  `transport_to_video_store`, `同行-运行`, `同行-确认`, and stop routing; the
  audit records an actual OD run and startup YAML/code loading.
- The legacy seam `转同行` is defined and tested with mocks but is not wired
  from the real legacy graph. Therefore `quest_runner_enabled=True` currently
  means standalone quest-only mode. It must not be documented as a one-shot
  legacy-plus-quest mode until Phase 11 removes the temporary quest-only branch
  in the same change.
- Quest and Trust are independent entry modes. Their logs, summaries,
  checkpoints, input owners, and resume decisions must stay mode-bound. A
  shared end node must report outcomes by entry mode rather than counting Trust
  work as invitations.
- The settings surface follows the OD language. Existing i18n tests cover
  English settings and Chinese/source fallback. New or revised repository
  documentation and source comments are English; game recognition strings,
  external keys, node labels, and localization contracts remain unchanged.

## Design constraints

- The quest adapter sends joystick movement only through `touch_drag_hold` and
  clicks only through the already gated controller path. It never calls
  `key_tap` or `btn_tap`, and it does not re-run `deny_click` after gating.
- Before each joystick pulse, capture a fresh frame and require
  `WORLD_COMPANION`; a false input result is `input_failed`. Every click has a
  bounded acknowledgement. Group, popup, unknown, consume, payment, shop,
  mini-game, combat, or mismatched-name evidence must result in zero input.
- `config_conflict` is checked before `_clock_mode()` and before any transport
  or screenshot side effect. The quest-only path does not call `Transport`.
- Stop groups C/D, including self-stopping confirm nodes, route to
  `同行-停止`, record the result, and send no click or joystick. They do not
  enter `结束`.
- Dry-run and perception-probe are read-only. They must log durable intents or
  probe events without dispatching input. Both flags together are
  `config_conflict`.

## Context: read / do not read

Read the Phase 6/7 contracts; the cited `app.py` node and helper regions;
`config.py`, `setting_flyout.py`, `quest/chain.py`, `quest/adapter.py`,
`quest/probe.py`; `tests/conftest.py`; gate/node/i18n tests; and the phase-08
report. Do not read or modify unrelated Ben nodes or Trust implementation.

## Files

- Create or revise: `knock_knock_mac/quest/adapter.py`.
- Modify: `knock_knock_mac/config.py`, `knock_knock_mac/setting_flyout.py`,
  `knock_knock_mac/app.py`, and the Knock Knock gameplay guide as needed.
- Create or revise: `tests/test_quest_app_gate.py`,
  `tests/test_quest_node_chain.py`, and the minimal baseline allow-list tests.

## Tasks

1. Build the adapter for screenshot/OCR/controller/time/stop callbacks. Use
   `touch_drag_hold` for joystick, `controller.click` for gated clicks, and
   no keyboard injection. A failed or stale input returns `input_failed`.
2. Keep `deny_click` as the single guard. Its text scope is the confirmation
   or card region, not dialogue text. Fixtures for `次数`, `¥`, wrong name,
   shop/payment, mini-game, combat, group, popup, and `UNKNOWN` must prove the
   controller receives zero input.
3. Preserve configuration defaults and bounds:
   `quest_runner_enabled=False`, `quest_character_ids`,
   `max_quests_per_run=3` (clamp 1..3), `quest_allow_imported=False`,
   `quest_dry_run=False`, and `quest_perception_probe=False`. The v1 flyout
   exposes only the runner switch; if imported profiles are enabled in a file,
   show a short warning and leave the import implementation to Phase 10.
4. In dry-run, inspect once, record a dry-run intent, and return
   `RunResult('stopped', 'dry_run')` without adapter input. In probe mode,
   capture and measure shift/heading/marker once per second for at most five
   minutes. Both flags together stop with `config_conflict` before reading the
   screen.
5. Keep the thin nodes:
   `同行-运行` runs the logged quest core;
   `同行-确认` reads contacts, matches occurrence-bound Done cards, and closes
   `COMPLETED`/`PENDING_VERIFY` without clicking a task;
   `同行-停止` logs guidance and returns `round_fail` without input.
   Normal quest-only completion routes to confirm then end. C/D from either
   run or confirm routes to stop.
6. Keep the future seam explicit: once the legacy graph is ready, statuses that
   currently enter `结束` may use `转同行 -> 同行-运行 -> 同行-确认 -> 结束`.
   Do not delete the old edge or remove quest-only entry until the real graph,
   invitation confirmation, summary ownership, and live tests are updated in
   Phase 11. Test both the current graph and the intended seam with mocks.
7. At `transport_to_video_store`, check config conflict first. Before the seam
   is wired, an enabled runner returns `同行模式` and enters quest-only nodes;
   it must not transport. When Phase 11 wires the seam, remove this temporary
   branch in the same change and add the graph test that forbids the old
   direct `Transport -> 同行-运行` path.
8. Keep legacy logging out of this phase. Phase 11 owns the separate legacy
   writer and cross-flow summary. The quest log must carry mode and occurrence
   identity so a shared end node cannot miscount results.
9. Save quest stop/novelty frames with the Phase 7 UID mask
   `(1380,1010)-(1920,1080)`; leave unrelated Ben saver behavior unchanged.
10. Document the v1 recovery route as an operational pointer: inspect the lock
    state and, only after human verification, remove the corresponding entry
    from `quest_progress.json`. There is no UI reset in v1 and no credential or
    raw UID belongs in repository documentation.
11. Keep the settings English/source-language rule in tests: OD English gets
    English plugin labels; Chinese/source mode preserves game recognition
    strings; unknown language follows the existing fallback. Repository prose,
    new identifiers, comments, docstrings, and test descriptions remain
    English.

## Verification

Current offline/OD evidence is in `tests/test_quest_app_gate.py`,
`tests/test_quest_node_chain.py`, and `tests/test_i18n_settings.py`: adapter
gating, config persistence, c-flags, quest-only routing, stop-chain zero-input,
dry-run/probe, and settings language behavior. The audit records a real OD
startup/run, but not live acceptance of every adapter coordinate, joystick,
popup, or seam case.

Required additions before acceptance:

- config conflict before clock/transport, flag-off legacy equivalence, and
  flag-on quest-only standalone execution;
- zero-input proof for every C/D result, group/popup/unknown initial state,
  consume text, and stale identity;
- dry-run/probe input exclusion and five-minute/stop bounds;
- mode-bound runlog and summary tests, including restart after switching
  quest/Trust and Type B checkpoint persistence;
- settings tests for OD English versus source-language recognition/fallback;
- live PlayCover checks for touch joystick, `pc_alt`, click coordinates, fresh
  ack, and popup/group guards, clearly marked as live rather than offline;
- `pytest -q tests/test_quest_app_gate.py tests/test_quest_node_chain.py tests/test_quest_runner.py tests/test_quest_replay.py`, then `pytest -q tests`, `python scripts/validate_plugin.py --repo . --strict`, and `git diff --check`.

## Acceptance

- [ ] Quest-only nodes run standalone with the flag enabled and old app flow is
  unchanged when it is disabled.
- [ ] The legacy seam is defined and mock-tested but remains explicitly
  unconnected until its Phase 11 prerequisites are verified.
- [ ] No input bypasses the guard; all C/D and ambiguous group/popup cases are
  fail-closed.
- [ ] Configuration, settings language behavior, runlog mode boundaries, and
  offline versus live evidence are documented and tested.
