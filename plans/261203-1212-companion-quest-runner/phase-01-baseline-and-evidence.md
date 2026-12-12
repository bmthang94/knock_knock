---
title: "Phase 1: Baseline and evidence"
status: in-progress
priority: P1
effort: 3h
dependencies: []
---

# Phase 1: Baseline and evidence

## Goal

Freeze the starting test and worktree state, then turn the observed companion-quest runs into reviewed, UID-redacted repository fixtures. Later phases must be able to replay the supported offline paths without the game. Missing observations remain explicit gaps; they are not filled by inference.

## Status split

- **Implementation:** complete for the baseline, fixture export, privacy filtering, and manifest work described here.
- **Offline coverage:** complete for the tracked fixture set, with known gaps listed below. The tracked fixtures are the authority for offline replay.
- **Live acceptance:** in progress. This phase does not claim that the missing Nangong Yu opening/confirmation frames, Lucia Trust toast frame, or other live-only behavior has been verified.
- **Evidence:** see `verification-261203-2323-quest-phase1.md` (historical reference unavailable on this branch) and `tests/fixtures/quest/MANIFEST.md` (historical reference unavailable on this branch).

## Context and constraints

- New or revised repository prose is English. Preserve exact game-recognition strings and integration keys; include an English gloss when a game string is needed for understanding.
- Quest-only starts from an ordinary world location. It does not require the Video store; this is an owner decision supported by the 2026-12-03 Lumina Square/Chenghui Ping observation.
- The two Nangong Yu opening choices and the invitation-confirmation dialog require owner-supplied, UID-redacted images before they can be replayed visually. If they remain unavailable, downstream phases must retain a text-only limitation rather than guess.

## Tracked versus local-only evidence

- Portable evidence is under `tests/fixtures/quest/`: reviewed masked frames/crops, filtered OCR, and cleaned navigation logs. The manifest records source, masking, and visual review.
- Raw captures under `.od-test/`, `.debug/zzz_od_mcp/screenshot/`, private archives, local stores, and `/tmp` helpers are local-only. They are source material, not tracked fixture authority, and must not be copied into the repository when unmasked or when they contain private state.
- Tests that depend on local-only navigation traces or external stores/scripts must report a skip or limitation. Their absence does not invalidate the tracked offline replay set.

## Files and owners

- Evidence reports: `plans/reports/prototype-261203-minimap-navigator.md`, `plans/reports/observation-261203-nangong-yu-companion-flow.md`, and `plans/reports/observation-261203-lucia-trust-flow.md` (compare with existing owner reports before copying; do not duplicate identical reports).
- Tracked fixtures and manifest: `tests/fixtures/quest/` and `tests/fixtures/quest/MANIFEST.md`.
- Clean navigation logs: `tests/fixtures/quest/nav_csv/`.
- Gameplay navigation: `docs/gameplay/knock-knock.md` (historical reference unavailable on this branch), which owns observed UI sequence and coordinate notes; this phase plan only points to it.

## Tasks

1. Run the baseline and record the result in the manifest:

   ```shell
   pytest -q tests
   python scripts/validate_plugin.py --repo . --strict
   git diff --check
   git status --short
   ```

   Keep pre-existing modified files and their intended scope unchanged.

2. Compare the three evidence reports with the existing owner reports using `cmp`. Copy only a missing or changed report; do not create duplicate stateful evidence.

3. Select only reviewed, UID-redacted source material from `.od-test/nav_proto/` and `.od-test/evidence/`:

   - Minimap pre/post crops for all rows of `joystick_log`, `block_probe_log`, `block2_log`, `quest_nav_log`, `quest2_log`, `lucia_nav_log`, and `focus_probe_log`.
   - Seven cleaned CSVs in `nav_csv/`. Remove absolute-path `pre`, `post`, `resp`, and `response` fields. Add `kind_norm` using `primary`, `retry`, `sweep`, `forward_after_sweep`, `focus`, or `manual`; rows without a source kind map `joystick_log` to `primary` and `focus_probe_log` to `focus`.
   - NPC-label crops with and without `◀▶` focus arrows, plus absent-label cases.
   - Full 1920×1080 frames only for recognized screens: contact card, invitation confirmation, loading, dialogue choices, black intertitle, Trust toasts (`信赖度提升` / `信赖度大幅提升`, “Trust increased” / “Trust greatly increased”), companion HUD, `退出同行` panel (“Exit companion mode”), exit confirmation, and the post-exit world.
   - Filtered OCR and dialogue logs needed for replay. Remove UID-region items, UID text, absolute paths, and incidental private fields.

4. In `MANIFEST.md`, record each fixture's source, approximate capture time, character, screen, recognition note, visual-review result, and `kind_norm` mapping. Explicitly mark the two Nangong Yu opening choices and invitation confirmation as text-only when no image/OCR fixture exists.

5. Keep the gameplay document factual. Record the observed order and the measured coordinates for `...` (~`(1417,901)`), invitation `确认` (“Confirm”, ~`(1151,650)`), interaction (`(1577,803)`), dialogue continuation (`(1524,960)`), and companion exit (`(362,71)` → `(970,735)` → `(1114,625)`). Mark which coordinates have two successful observations, and state that these notes apply to quest-only; legacy behavior remains owned by its existing path.

6. Keep uncertainty visible: one run per character, mutable meeting points/obstacles, the unresolved street/level-mismatch choice, and the absence of `自由同行` (“Free companion mode”) for the old Ben flow are observations or limits, not general rules.

## Verification

- Run `pytest -q tests` and compare with the recorded baseline; no regression may be attributed to this phase.
- `rg -n "UID" tests/fixtures/quest` must not expose a real UID.
- `rg -n '[0-9]{9,}' tests/fixtures/quest` must be empty. Filter OCR by UID-region coordinates `(1380,1010)`–`(1920,1080)`, not by text alone.
- Visually review every tracked full-frame image and verify that source paths are not absolute.
- Run `git diff --check`; do not treat untracked raw sources as repository evidence.

## Acceptance

- The baseline and fixture export are documented by the verification report and manifest.
- The tracked fixture set can build the supported Phase 2/3/4/6 offline replays without launching the game, while its known text-only and missing-screen limits remain visible.
- No UID, unmasked capture, tokenized URL, or absolute local path enters the tracked fixture set.
- **Remaining acceptance:** obtain and review the missing Nangong Yu opening/confirmation imagery, the Lucia Trust-toast frame, and any live evidence needed by later phases. Until then, keep this phase `in-progress`.
