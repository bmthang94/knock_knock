# Nav heading flip analysis — 2026-12-04

Scope: offline analysis of `.od-test/nav_trace/roof1..roof8`; no game/OD/MCP input was touched. `follow3.py` was written but not run.

## Evidence table

Offline script: `.od-test/nav_trace/analyze_heading_flip.py`.

```text
[roof7] iteration heading dist phi ring23/28
0 83.0 21.4 123 85/83
1 297.0 18.8 -93 273/289
2 118.0 21.4 87 119/115
3 284.0 19.1 -78 303/282
4 78.0 21.6 128 77/79
9 298.7 19.0 -93 299/290
10 114.0 21.3 92 103/122
11 282.7 19.1 -77 306/280
[roof7] heading_pairs=20 near180=11 mean_abs_delta=145.3 dist_sign_changes=16/17

[roof8] iteration heading dist phi ring23/28
19 94.7 21.0 108 92/95
20 306.7 18.4 -104 307/290
21 97.7 20.6 -76 94/97
22 123.0 23.5 80 121/126
23 84.0 21.9 122 95/83
24 292.3 19.1 -87 139/293
25 99.0 None 107 99/99
26 292.7 19.1 -87 116/293
[roof8] heading_pairs=10 near180=5 mean_abs_delta=105.2 dist_sign_changes=4/7
```

I also viewed consecutive minimap crops from roof7 iterations 0–3 and roof8 iterations 19–22. In those crops the minimap remains north-up and the yellow player/camera cone visually points the same way; it does not rotate 180° between the frames where `camera_heading` flips.

## Cause assessment

| Candidate cause | Proof level | Assessment |
|---|---|---|
| `camera_heading` ring/arrow front-back ambiguity or vision artifact | **High confidence, not mathematically proven** | Most likely. Ring readings themselves jump ~180° (roof7: 85/83 → 273/289 → 119/115; roof8: 92/95 → 307/290 → 94/97) while the saved crops show the cone visually unchanged. The cone is roughly front/back symmetric in the hue-ring measurement and illumination/avatar occlusion changes which end dominates. |
| Real camera auto-rotation by 180° after each pulse | **Refuted for the inspected large flips** | If the camera truly rotated 180°, the yellow minimap cone would visibly point the opposite way. It does not in consecutive crops. Small real camera rotation is still possible and must be handled, but it does not explain these jumps. |
| Avatar marker/yellow cone occlusion making the estimator unstable | **Plausible contributing hypothesis** | The avatar marker and route dots sit near the cone in several frames; lighting also alternates. I did not isolate which occlusion dominates. |
| Minimap rotating with camera | **Refuted as the main mechanism** | Prior measurements and these crops are consistent with a fixed north-up minimap; the map itself does not rotate 180°. |
| Oscillation in distance caused by wrong phi | **Proven correlation** | roof7 distance alternates 21.4 → 18.8 → 21.4 → 19.1 → 21.6 and sign changes 16/17 times; phi also flips with heading (123 → -93 → 87 → -78 → 128). This is exactly a feedback loop caused by trusting the flipped heading. |

What is proven: the raw estimator emits near-opposite headings, phi follows those headings, and distance oscillates. What remains hypothesis: the exact visual feature inside the cone/ring that flips the estimator.

## follow3 algorithm in 10 lines

1. Capture one full frame and analyse screen/OCR.
2. Stop on dialogue `跳过`, non-world screen, 245 s timeout, or NPC label `南宫羽` centered in x 860..1160.
3. Extract the minimap from the full frame and pick the next purple route dot, with hysteresis from the previous dot bearing.
4. Do not trust raw `camera_heading` as an absolute direction; use it only to seed two cold-start candidates `h` and `h+180`.
5. Send short joystick pulses with the established convention `x2=381+80*(-sin(phi))`, `y2=779+80*(-cos(phi))`.
6. After each pulse measure minimap background shift with `quest.shift.measure`.
7. If the shift proves movement, estimate heading as `heading_est = theta_move - phi_sent`; this removes the 180° ambiguity using physical motion.
8. Keep outcome memory per 45° offset: reward movement/lower distance, penalize no movement/higher distance.
9. If blocked, try the next candidate/offset in short pulses; once heading is known, prefer offset 0 then ±45, ±90, ±135, 180.
10. Re-estimate heading after every successful pulse, so slow real camera auto-rotation can be tracked without trusting the raw fan estimator.

## Files

- `.od-test/nav_trace/follow3.py` — written, **not run**; compiled successfully.
- `.od-test/nav_trace/analyze_heading_flip.py` — offline analysis helper; run only on saved traces/crops.
- `plans/reports/nav-heading-analysis-261204.md` — this report.

## Limits

- `follow3.py` still depends on purple route dots being visible; it does not solve stair/level selection.
- Distance text is only a weak outcome signal because OCR sometimes disappears and distance quantizes to about 0.1–0.5 m.
- The minimap-shift measurement may be ambiguous when the player is pressed against walls or lighting changes strongly; the controller treats it as no proof rather than guessing.
- The exact pixels causing the cone front/back ambiguity were not isolated; doing so requires synthetic mask/ring inspection or more controlled live frames.

## Live samples that would settle remaining doubts

1. Stand still and capture 10 frames without input: if raw heading alternates while the character/camera truly does not move, the estimator artifact is fully isolated.
2. Use a fixed manual camera direction, then walk forward once and capture pre/post full frames plus minimap crops: compare `theta_move - phi` with raw fan heading.
3. Repeat with the avatar marker far from the cone vs overlapping it, to test whether occlusion is the trigger.
4. Capture one controlled manual camera rotation of about 90° to measure how quickly the game camera/minimap cone follows real movement.

## Suggested live command

Run from the worktree only when the game is in the same roof-route state and the owner approves input:

```bash
/Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python .od-test/nav_trace/follow3.py roof9 40
```
