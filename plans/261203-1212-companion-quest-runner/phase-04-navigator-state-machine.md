---
title: "Phase 4: Navigator state machine"
status: in-progress
priority: P1
effort: 13h
dependencies: [2, 3]
---

# Phase 4: Navigator state machine

> Historical snapshot from commit `24918e0`; implementation and tests described below are not present on the main revision used to restore this plan. See the [Navigation resume plan](./navigation-resume-plan.md) for the current investigation and evidence limits.

## Goal

Implement the `Navigator` measurement → joystick pulse → shift measurement → obstacle escape → NPC focus loop through `QuestPorts`. Validate it with a 2D simulator and replay of the cleaned CSV traces. The navigator never clicks; optional camera-facing and camera-bearing drags exist behind explicit, default-off flags. The original implementation contract is recorded in `phase-04-contract.md` (historical reference unavailable on this branch).

## Status split

- **Implementation:** complete for geometry, navigator, simulator, reason-code emitters, and offline tests.
- **Offline coverage:** complete for the simulator cases and bounded CSV replay. Replay is intentionally diagnostic: 18 of 44 scored pulses matched the hand trace and 26 diverged with closed explanations; the plan does not use a 95% match gate.
- **Live acceptance:** in progress. Later evidence reaches NPC/focus on limited routes, but continuous sweep/focus behavior, optional camera-drag calibration, alternative routes, and interruption boundaries remain unverified. No automatic stair search is claimed.
- **Evidence:** see `verification-261204-0116-quest-phase4.md` (historical reference unavailable on this branch) and the contract report. These reports record evidence; source and tests remain the executable owners.

## Context and safety boundary

- Inputs are from the cleaned logs in `tests/fixtures/quest/nav_csv/` and the prototype report. Raw `.od-test` captures are local-only; replay consumes tracked redacted crops and log values.
- The joystick is camera-relative: `phi = wrap180(b - h)` and `off = R * (-sin(phi), -cos(phi))` (x right, y down). Use center `(381,779)`, radius `80`, `move_time=0.1`, `hold_time=0.9`, and settle `0.8 s`; the older Bagel center `(403,780)` is not used.
- Heading may be wrong by +57.9° or +85.0° after a strong turn. Use `h_est` only after a primary/retry pulse with `d >= 10`, phase/template agreement, and a >40° discrepancy from expected heading; otherwise measure three frames. A spread >8° waits/retries, then permits a 0.25 s probe, at most three consecutive probes before `heading_unreadable`. Always log `h`, `h_est`, and `theta_move`.
- A dropped game input is retried exactly once before the pulse is treated as blocked. After a successful escape pulse, continue 2–3 pulses while each still moves ≥3 px before recalculating.
- Focus requires the exact NPC label and two consecutive `ARROWS` frames. The interaction coordinate `(1577,803)` is a runner-owned click, not a Navigator action. A persistent interaction template is not enough evidence.
- `allowed_world_screens` is the input safety boundary. The default is `(WORLD_COMPANION,)` for Type B companion navigation; the Trust caller explicitly supplies `(WORLD_PLAIN,)` for its normal-world navigation. A missing marker near an NPC can mean a scripted NPC movement or quest transition, so wait passively before declaring loss. Any screen outside the configured tuple stops before a joystick pulse.
- `use_camera_face` and `camera_bearing_enabled` are both `False` by default. When explicitly enabled and `camera_drag` is available, the navigator may issue bounded `camera_face`/`camera_bearing` drags under their own distance, error, and drag-count gates; a failed drag stops with `input_failed`. These optional drags do not authorize clicks.
- All stop codes come from `quest/errors.py`; no arbitrary retry or unbounded loop may bypass the safety table.

## Files and API

- Create/maintain `knock_knock_mac/quest/geometry.py`, `quest/navigator.py`, `tests/sim_world.py`, `tests/test_quest_geometry.py`, `tests/test_quest_navigator.py`, and `tests/test_quest_replay_nav_csv.py`.
- `NavConfig` keeps the current source defaults: `joy_center=(381,779)`, `joy_radius=80`, `pulse_move=0.1`, `pulse_hold=0.9`, `settle=0.8`, `short_hold=0.25`, `nudge_radius=5`, `moved_px=3.0`, `max_pulses=80`, `max_seconds=1500`, `max_no_progress=8`, `meters_regress=5.0`, `sweep_hold=0.5`, `sweep_alphas=(90,-90,45,-45,135,-135,180)`, `focus_nudges=(0,45,-45,90,-90,180)`, `max_focus_pulses=14`, `close_marker_px=14`, `center=PLAYER_CENTER`, `heading_frames=3`, `heading_interval=0.15`, `heading_retries=2`, `heading_wait=0.3`, `max_heading_probes=3`, `progress_min=1.5`, `no_net_window=12`, `no_net_drop=5`, `escape_forward=3`, `escape_min_d=3`, `h_est_min_d=10`, `h_est_dev=40`, `lost_rounds=3`, `lost_wait=0.5`, `npc_wait_s=10`, `max_npc_waits=3`, `label_zone_px=30`, `level_min_m=3`, `max_unstable=3`, `ambiguous_wait=0.3`, `max_rounds=400`, and `absolute_camera_dirs=(0,90,180,-90)`.
- Current source also keeps bounded optional escape/camera features disabled by default: `escape_enabled=False`, `escape_trigger_window=6`, `escape_net_m=0.5`, `escape_max_mean_m=12`, `escape_trigger_pulses=8`, `escape_drop_m=1`, `escape_max_cycles=2`, `escape_pulse_hold=0.6`, `use_route_dots=False`, `use_blocked_memory=False`, `use_camera_face=False`, `allowed_world_screens=(WORLD_COMPANION,)`, `face_before_interact=True`, `face_tolerance_deg=12`, `face_turn_hold=0.08`, `face_max_turns=4`, `face_close_m=3.5`, `facing_marker_min_px=6`, `close_servo_max_pulses=6`, `blocked_pulse_px=1.5`, `camera_face_min_m=5`, `camera_bearing_enabled=False`, `camera_bearing_max_drags=12`, `camera_bearing_min_error_deg=25`, `feet_center=(960,820)`, and `feet_zone_px=150`.
- `NavResult.status` includes `focused`, `timeout_nav`, `user_stop`, `unsafe_screen`, `lost_target`, `focus_exhausted`, `level_mismatch`, `blocked`, `no_net_progress`, `heading_unreadable`, and `input_failed`. Navigator does not return an interaction-ready status and never calls `click` or `now`; camera drags are a separate, opt-in port.
- Every pulse checks `is_stopped()` and fresh evidence for a screen in `allowed_world_screens`. `AMBIGUOUS` shift is measured again once and does not count as movement. Primary/retry/forward/escape pulses with progress `<1.5 px` increment the consecutive no-progress counter; a 12-pulse inside-marker window with less than 5 px reduction yields `no_net_progress`. Sweep, back, heading-probe, and focus pulses count toward `max_pulses` but not `max_no_progress`.
- A blocked primary performs the seven sweep alphas (`phi + alpha`), sends a forward pulse after a moved sweep, continues 2–3 successful forward pulses, then backs off two pulses (`alpha=180`, hold `0.9`) and retries once. If still blocked, stop with `blocked`.
- Focus uses family A (six relative NPC nudges, radius 80, hold 0.25) then family B (four absolute camera directions, radius 5, hold 0.25). `level_mismatch` is allowed only after both families, `ABSENT` focus, and an off-screen indicator still over 3 m; otherwise use `focus_exhausted`. Marker `None` with NPC evidence waits 10 s up to three times, then `lost_target`.
- Keep the chosen navigator center explicit: `PLAYER_CENTER=(113.1,102.2)` is the default for navigator heading/bearing, while Phase 3's `(100,100)` remains the low-level compatibility default. The outside evidence does not yet prove that `PLAYER_CENTER` is better; record both in live calibration before changing the default.
- Log `pulse, kind, h, h_est, b, phi, joy_x2, joy_y2, d_px, theta_move, status, note` plus hold/radius/alpha/source so later live work can compare behavior without reconstructing input.
- The simulator models walls, columns, kiosks, stairs, narrow corridors, fixed/slow NPCs, camera drift, 25% first-pulse input loss, ±5° heading noise, correlated post-turn outliers, and 20% inertia. It may inject `Shift` to isolate Navigator decisions from Phase 3.

## Verification

```shell
pytest -q tests/test_quest_navigator.py tests/test_quest_geometry.py tests/test_quest_replay_nav_csv.py
pytest -q tests
python scripts/validate_plugin.py --repo . --strict
```

The simulator and replay must cover straight movement, diagonal wall slip, L corridor, kiosk/statue escape, blocked wall, two-level/`level_mismatch`, scripted NPC movement, NPC behind the camera (`focused`, not `level_mismatch`), 10-second marker loss, permanent loss with/without label, correlated heading outliers, inertia, stop/user-stop, unreadable heading, successful probes, pulse/time/no-progress bounds, `AMBIGUOUS` remeasure, missing ports, input failure, and an unknown screen that sends no later pulse. Geometry must reproduce the recorded pulse-3 relation (`phi≈128.8` → `theta≈26.1°` at `h≈262`).

## Acceptance

- All simulator cases end with the intended status within `max_pulses`, `max_seconds`, and `max_no_progress`.
- No path sends a joystick pulse outside a freshly verified screen in its configured `allowed_world_screens`; Type B and Trust use different explicit world-screen boundaries. No Navigator path clicks. Camera drags remain opt-in and bounded by their flags and limits.
- Pulse logs are sufficient to compare with the tracked CSVs, including explained divergence.
- **Remaining acceptance:** live calibration of heading center, focus/interaction stability, settle and zone thresholds, sweep/fallback routes, camera/servo behavior, and intentional interruption recovery. Keep this phase `in-progress` until those live limits are accepted.
