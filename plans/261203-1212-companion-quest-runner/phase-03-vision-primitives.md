---
title: "Phase 3: Vision primitives"
status: in-progress
priority: P1
effort: 7h
dependencies: [1, 2]
---

# Phase 3: Vision primitives

## Goal

Provide the offline image readers used by the navigator: minimap crop, camera heading, purple target marker, minimap shift, off-screen distance, and NPC focus arrows. The original implementation contract is recorded in `phase-03-contract.md` (historical reference unavailable on this branch).

## Status split

- **Implementation:** complete for `quest/minimap.py`, `quest/shift.py`, `quest/focus.py`, their tests, and the reviewed supplemental crops.
- **Offline coverage:** complete for the recorded synthetic/fixture cases. The original `<3 px` player-center criterion was not met: the measured player center is approximately `(113.1,102.2)`, about 13 px from `(100,100)`. This is recorded as an offset, not hidden as a pass.
- **Live acceptance:** in progress. Focus on bright/complex backgrounds, heading ground truth, and runtime threshold calibration remain unverified. Phase 4 currently uses `PLAYER_CENTER` by default while preserving the `CENTER` override; live calibration must validate that choice before it is treated as final.
- **Evidence:** see `verification-261204-0025-quest-phase3.md` (historical reference unavailable on this branch) and `tests/fixtures/quest/MANIFEST.md` (historical reference unavailable on this branch).

## Context and constraints

- Start from the project's prototype and `plans/reports/prototype-261203-minimap-navigator.md` (historical reference unavailable on this branch). Do not import or copy Bagel code or docstrings: Bagel's GPL implementation is only an algorithm reference; this plugin remains MIT.
- Input frames are BGR 1920×1080, matching `QuestPorts.screenshot`; minimap crop `(1552,153,1762,408)` is 210×255 and is resized non-uniformly to 201×201. Keep the original-pixel scale `(210/201,255/201)` in the executable owner.
- The minimap keeps north fixed and does not rotate with the camera, supported by the recorded 14 camera-only pairs. Camera-only shift is ≤0.09 px; a still pair is ≤0.05 px in the source observation. The approximate 6 px/m value is not a primary logic threshold.
- Supplemental crops copied from `.od-test` are local-only source material; only their UID-redacted crops/JSON in `tests/fixtures/quest/` are portable evidence. Do not make raw `.od-test` paths a runtime dependency.

## Files and API

- Create/maintain `knock_knock_mac/quest/minimap.py`, `quest/shift.py`, and `quest/focus.py`, plus `tests/test_quest_minimap.py`, `tests/test_quest_shift.py`, and `tests/test_quest_focus.py`. Reuse `trust/assets/ben-interact.png` only as a necessary template signal; it is never sufficient evidence for a click.
- `crop_minimap`, `camera_heading`, and `heading_median` return `None` when confidence is insufficient. `heading_median` uses three frames and rejects spread >8°.
- `find_marker` returns `Marker(x,y,kind)` for `inside`/`edge`; marker stability requires <6 px. `target_bearing` is parameterized by center.
- `shift.measure` reports phase and template shifts. `agree` requires ≤1.5 px disagreement. `classify_move` returns `AMBIGUOUS` when they disagree, `MOVED` at original-pixel distance ≥3.0, otherwise `STILL`. `theta_move` follows the recorded north-facing convention and is checked against the pulse-3 reference (~26.1° at `phi=128.8`, `h=262`). Mask radii 20/28/36 remain sensitivity-test values; the operational mask is 28.
- `offscreen_indicator` reads `\d+(\.\d)?m`; multiple conflicting distances return visible-without-distance, not a guess.
- `label_has_arrows` must match the exact target NPC name and distinguish `ARROWS`, `PLAIN`, `ABSENT`, and `AMBIGUOUS`. `AMBIGUOUS` is never treated as focused. Arrow recognition uses the image around the OCR label; OCR punctuation such as `<`/`>` is only tolerance.
- `interact_ready` is necessary but insufficient. The click gate requires the interaction template plus two consecutive `ARROWS` observations. The button's persistent presence on world screens is a known false-positive risk.
- Keep measured constants and their source in docstrings; do not scatter unexplained thresholds.

## Verification

```shell
pytest -q tests/test_quest_minimap.py tests/test_quest_shift.py tests/test_quest_focus.py
python scripts/validate_plugin.py --repo . --strict
```

The focused tests must cover synthetic shifts `(0,0)`, `(7,-4)`, `(15,10)` within 0.5 px; a synthetic 12° rotation that is not movement; 14 camera-only pairs below 0.3 px; still pairs below 0.1 px; seven initial frames with marker detection and heading; the recorded movement distances (~31.4, 15.3, 7.3, 16.7, 33.0 px); arrow/plain/absent/ambiguous cases; and the interaction-template false-positive case. On at least 20 moved CSV pairs, phase/template agreement must be ≤1.5 px for ≥75%; disagreement must be `AMBIGUOUS`, and Phase 4 must remeasure once without counting it as movement. Include dark-wall, occluded-marker, one-sided-arrow, and plain-label negative cases.

## Acceptance

- Offline vision tests pass, no Bagel code is imported, and no unmasked/UID-bearing fixture is used.
- Every reader fails closed with `None` or an explicit ambiguous state rather than guessing.
- **Remaining acceptance:** validate `PLAYER_CENTER` versus `CENTER` with live heading evidence, validate focus on bright backgrounds, and calibrate `label_zone_px`, `close_marker_px`, and timing with the navigator. Keep this phase `in-progress` until those live limits are resolved or explicitly accepted.
