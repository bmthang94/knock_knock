---
title: "Phase 2: Quest profiles and contracts"
status: in-progress
priority: P1
effort: 4h
dependencies: [1]
---

# Phase 2: Quest profiles and contracts

## Goal

Provide data-driven quest profiles, a safe JSON loader, observation and screen contracts, progress locking, and the fail-closed reason table. This phase owns no navigation or game input. The original implementation contract is recorded in `phase-02-contract.md` (historical reference unavailable on this branch).

## Status split

- **Implementation:** complete for the profile package, loader, observer/screen contracts, progress store, guard, reason table, and unit tests. The bundled profile directory now includes the original Lucia/Nangong profiles plus the later Nangong Feather Sun and Remiel profiles; discovery and validation, not a hard-coded two-profile list, are the contract.
- **Offline coverage:** complete for the tracked fixtures and synthetic negative cases. The Nangong Yu opening choices remain text-only, and prompt anchors are temporarily answer text where no prompt fixture exists.
- **Live acceptance:** not claimed by this phase; live profile and runner evidence belongs to later live-verification phases.
- **Remaining acceptance:** replace text-only/prompt-substitute evidence only when reviewed fixtures exist; do not infer prompts or broaden click policy.

## Context and constraints

- Follow the nearby `trust` module's data/type style, but do not modify `trust/*`. Define `QuestSource` in `quest/profiles.py`; import only shared types that are genuinely needed.
- `plan.md` owns the reason/lock contract; `quest/errors.py` is the single executable reason-table owner.
- New or revised repository prose is English. Preserve exact recognition strings and integration keys, with English glosses where useful.
- Profile JSON is recognition data, not an execution script: no coordinates, commands, paths, URLs, code, or pulse counts.

## Files and implementation contract

- Create the `knock_knock_mac/quest/` profile, observer, screen, dialogue, guard, error, progress, and minimal run-result modules; create the corresponding `tests/test_quest_*.py` unit tests. The exact public surface is maintained in `phase-02-contract.md` (historical reference unavailable on this branch).
- `QuestProfile` keeps stable `character_id` and `event_id` (for example `lucia_special_recipe` and `nangong_tycoon`), contact/full names, card title, tracker/intertitle anchors, typed steps, exit patterns, and notes. A choice may list multiple answers, each with `preferred` and `source`.
- Profile JSON has `schema_version`, `additionalProperties: false`, at most 64 KiB, at most 100 steps, and strings no longer than 200 characters. The standard-library validator rejects duplicate keys, `NaN`/`Infinity`, depth over 6, control/hidden/bidi characters, malformed IDs (`^[a-z0-9_]{1,40}$`), bad `<name>` placeholders, forbidden executable/path-like data, and duplicate normalized card titles.
- `QuestSource` is `observed|guide|imported|unknown`. In v1, only `preferred` answers with `source=observed` may be clicked. Guide/imported/unknown answers stop as `unverified_step`.
- `QuestProgressStore` persists `INVITE_UNCONFIRMED → IN_PROGRESS → COMPLETED | PENDING_VERIFY → CLOSED_DONE | CLOSED_EXPIRED`. Writes use a same-directory temporary file plus `os.replace`. `close_expired` is reserved in v1. `begin_real_run(run_id)` is the only public `run_seq` increment, is called exactly once after the first contact-list read of a real run, and is never called for `quest_dry_run` or `quest_perception_probe`. Corrupt state raises `ProgressUnreadable` without writing.
- Type B companion cards may start a fresh occurrence when a newly observed eligible pending card appears after a prior `CLOSED_*` record; the title alone is not an occurrence key, and a date change is not proof of a new occurrence. For the Type B primitive, `mark_pending` accepts no record or a `CLOSED_*` record; other states raise `LockConflict`, which the caller converts to `possible_prior_invite`.
- The current Trust runner suppresses replay for `COMPLETED`, `PENDING_VERIFY` and closed records. Before supporting a repeat, a future runner must bind an independently verified new schedule occurrence to the same character and task. A title, clock change, missing preview, or date rollover is insufficient. Unresolved verification remains pending and must be handled by read-only reconciliation; it must not be silently reopened as a fresh task. Preserve the accepted sequence threshold where it applies: `run_seq - set_seq <= 1` is `awaiting_done`, and `>= 2` is `possible_prior_invite`.
- The Lucia profile uses the observed strings for `卢西娅`, `特供食谱`, the Chenghui Ping tracker, and the four recorded answers. The coffee answer is only the first surveyed choice; its Trust effect is unknown.
- The Nangong Yu profile uses `南宫羽`, `大富翁南宫羽`, and the Lumina Square tracker. The two opening answers (`今天有什么计划？` and `那就出发吧`) are `observed` but currently have origin `text-only, no fixture`; later observed answers remain explicit data.
- `QuestObservation` excludes OCR items whose centers fall in `(1380,1010)`–`(1920,1080)`. `QuestPorts` is BGR at 1920×1080 and defaults missing capabilities to `None`/fail-closed.
- `QuestScreen` includes `CONTACT_LIST`, `CARD`, `INVITE_CONFIRM`, `LOADING`, `WORLD_PLAIN`, `WORLD_COMPANION`, `WORLD_FREE`, `DIALOGUE`, `CHOICE`, `INTERTITLE`, `EXIT_PANEL`, `EXIT_CONFIRM`, and `UNKNOWN`; Trust toast is an overlay, not a screen. `CARD` requires the observed `赴约对象` (“Date partner”) and `开始邀约同行` (“Start companion invitation”) anchors in the right pane. `CARD` and `CONTACT_LIST` are compatible. `CHOICE` requires the option-icon rows near y≈555/650 (±25) and exactly one OCR line in the corresponding x/y band.
- `decide_dialogue` never clicks by position. Unknown multi/single options stop with `unknown_choice`/`unknown_single_option`; a step with an unverified source stops with `unverified_step`; Trust toast is supporting evidence only, never an exit condition.
- `gated_click` captures and observes a fresh frame before every click. Fixed consume keywords remain in code. It denies count/payment/shop/unknown screens, target-name mismatches, and missing capabilities; denied input must not call `ports.click`.
- `ReasonCode` and its A/A′/B/C/D groups must remain bidirectionally covered by the emitter/pending/reserved test. `close_expired(` is allowed only in the progress store and its tests. Phase 4/5/6/7 remove their own emitted codes from `PENDING_EMITTERS`.
- A third profile is supplied as JSON test data only; it must run through the pure dialogue decision function without changing code or the bundled profile registry.

## Verification

```shell
pytest -q tests/test_quest_profiles.py tests/test_quest_profile_loader.py tests/test_quest_decisions.py tests/test_quest_errors.py tests/test_quest_progress.py tests/test_quest_guard.py
pytest -q tests
python scripts/validate_plugin.py --repo . --strict
```

The focused tests must cover atomic progress/corrupt-file behavior, sequence thresholds, guard denial and no-click behavior, duplicate/oversized/unsafe profile data, screen precedence and toast overlays, choice-band filtering, fail-closed dialogue, exact recognition strings, and the JSON-only third profile. Treat local-only fixture or external-store skips as reported limitations, not as portable evidence.

## Acceptance

- The bundled profile set, schema/loader, contracts, reason table, progress store, guard, and tests are shipped and green without changing Ben's `trust/*` files.
- Every bundled answer has an explicit valid source; unverified steps stop safely.
- The fake third profile executes from JSON data alone.
- **Remaining acceptance:** live visual confirmation of text-only openings and prompt anchors, plus later tightening of image classifiers and runner behavior. Keep this phase `in-progress` until those evidence gaps are either supplied or explicitly accepted as limits.
