# Live camera-turn navigation experiment, 2026-12-04 (Task B)

Status: DONE_WITH_CONCERNS. Live game, PlayCover touch UI, quest tracker `和真斗对话` (Lucia chain), place 澄辉坪, period 凌晨.
Evidence root: `.od-test/nav_trace/` (all paths below are relative to the worktree). Script: `.od-test/nav_trace/camera_nav.py`.

Budget used: 55 / 60 camera drags, 32 / 120 joystick pulses. No purchase, no combat, no interaction pressed, and no dialogue started.
Menus opened: one, on purpose. The Switch Mode screen (`时段选择`) was opened with the HUD clock icon (396,92) to read the period. It was only read (`调整时段` was not pressed), then closed with (116,55) back to the world (`nav2/002_period_switch.png`, `nav2/003_period_back.png`).

## 1. How to turn the camera

| Input | Start area | Registered (turned > 3°) |
|---|---|---|
| MCP `touch_drag` (move_time 0.3–1.0, hold 0.1–0.2) | (1300,500), (960,250), (1200,700); ±100/±200 px | **0 / 7** (calib1, calib2) |
| MCP `drag`, duration 0.2 | (1300,500) ±100/±150 | 3 / 6 (calib3, calib4, calib5) |
| MCP `drag`, duration 0.2 | (960,300) ±50, (600,300) ±50 | 1 / 4, and that one only 4° (calib4) |
| MCP `drag`, duration 0.2 | **y=459, drag centred on x=960**, ±60…±150 | calib5 3/4, calib6 **5/5** |
| same band, ±50 px | | **1 / 8** (face1); too short |
| same band, 65–260 px, inside the closed loop | | 9 / 18 (face2) |

- Why `touch_drag` fails: it presses, waits 50 ms (`TOUCH_PRESS_WAIT`), then moves. PlayCover only treats a drag as a camera swipe when movement starts right after the press. MCP `drag` presses and moves at once (`drag_mouse`, no press wait), which matches the Bagel `flick_camera` finding. Use `drag`, not `touch_drag`, for the camera.
- **Sign:** drag right (+dx) = camera turns right = minimap cone heading decreases (clockwise) = target marker moves left on screen. Every registered drag agreed.
- **Size (registered drags):** median ≈ **0.39 °/px (≈ 2.6 px per degree)**, spread 0.22–0.83 °/px. Small drags are weaker per pixel:
  - 60 px → 14–23°
  - 80 px → 24–31°
  - 150 px → 64–71°, with one +125° outlier
  - Model in the script: `|deg| ≈ 0.57 × (|dx| − 27)`, minimum drag 65 px, maximum 260 px.
- **Marker on screen:** about **19.5 px per degree of yaw** (17–23 measured). The centring tolerance of 120 px is therefore about 6°. This is finer than the smallest drag that registers reliably (about 22°), so the loop sometimes overshoots and pushes on with the marker 120–300 px off centre.
- **Reliability:** about 50–100% of drags register depending on the session. Never assume a drag turned the camera; re-measure after each one (the loop does).
- Yaw source: the yellow minimap cone gives a stable heading, noise under ±0.5° when standing still (`cone_heading`). The minimap is north-up and does not rotate with the camera, so phase correlation on its wall lines gives player movement. It read 0.0 px on every camera-only frame (face1, calib6) and 6–20 px per moving pulse.

## 2. Face-then-forward results

| Run | Strategy | Result |
|---|---|---|
| zd3 (earlier session, old `follow_zhendou.py`) | screen-space follower, offsets on stuck | 25 pulses at the 不掩 door alcove, distance stuck at 15.7 m (once 18.0 m); never left |
| **face1** | pure face-then-forward (marker centred at x=1018, then joystick straight up (381,779)→(381,699), 0.5 s) | **Failed.** 4 pulses, minimap shift **0.0 px every time**. Lucia only turned her body to face the pillar or wall between the window and the stairs (`face1/cmp_pulse.png`). Stopped by the 4-pulse no-progress rule. |
| **face2** | face-then-forward plus fixed escape angles 45,135,0,180,270 when a pulse does not move | **Got out of the alcove and up the stairs, reached 真斗, then overshot.** See below. |
| nav1 | camera untouched, screen-space joystick, from 4.0 m | 2 pulses → 2.8 m, just behind 真斗 (`nav1/003_p002.png`) |
| nav2 | same plus side-step memory; period read first | Distance 1.5–2.1 m. It then went back and forth sideways (marker at the player's feet), 6 pulses with no progress (`nav2/011_p007.png`) |

face2 step by step (`face2/trace.jsonl`, `face2/cmp_a.png`, `cmp_b.png`, `cmp_c.png`):
1. Forward, then escape 45°: blocked (0 px). Escape 135°: 6 px, then blocked.
2. **Escape 0° (camera-right):** 15, 18, 19 px. This left the alcove past 黄花狸. The distance rose to 19.8 m because the route curves around.
3. Re-faced the target (one −178 px drag ≈ +67°), then walked forward. Minimap distance to 真斗 went 100 → 83 → 70 → 65 → 49 → 32 → 13 px. That covered the staircase next to the INDESTRUCTIBLES shop (`face2/017_p010.png`, `018_p011.png`), with 真斗 standing at the top (`020_p012.png`).
4. **p014 (`face2/022_p014.png`) was the goal state.** The plate read `狛野真斗` at x≈1082 (centred), the purple star was above him, and the interact button was lit. My label filter wanted the exact text `真斗`, so it missed this frame and kept walking. It then circled 3.4–5 m around him until the camera-drag cap stopped it. The filter is now fixed (contains `真斗`, not `对话`, y>220).

Answers to the handoff questions:
- **Does facing the target first get the player out of the alcove? No, not by itself.** Facing the target and pushing straight up runs into the solid wall or pillar every time (face1: 0 px over 4 pulses). It only works with a blocked-pulse side-step. The side-step that worked was camera-right (east here) for 3 pulses.
- **Up the stairs? Yes, once out of the alcove.** After the side-step, facing the target and pushing forward climbed the right-hand staircase in 7 pulses (minimap distance 100 → 13 px). The old follower never left the alcove in 25 pulses (zd3).
- **The staircase on the left:** none of the runs used a left staircase. The stairs at the start view sit right of 黄花狸 (ahead-right of the alcove), and that is the flight face2 climbed. The 135° and 180° escapes (camera-left) moved 6 px or less.
- **Weak spots:**
  - Drags under about 60 px do not register.
  - Near the target (< 5 m), 65 px drags (about 22°) are too coarse for a 6° tolerance. The loop overshoots and circles. A 0.5 s hold also overshoots at 2–3 m.
  - When the marker sits at the player's feet (< 2 m), the screen-space vector is almost horizontal, so the player goes back and forth sideways (nav2).
  - In pin mode (target in view, purple star clamped to the top edge) there is **no distance text**. Progress must come from the minimap (avatar ring when visible, which flickers about 50%, plus minimap odometry).

## 3. Blockers (owner facts applied)
- A standing NPC or object is solid; you cannot walk through it.
- Civilian NPCs and objects can appear at random or by period. Ordinary NPCs do not walk around within a period; invited Trust agents do.

How the script applies this (`nav` mode):
- It never waits for a blocker to clear.
- A pulse with under 1.5 px of minimap movement is recorded as blocked: world bearing, odometry cell (4 px), place (`quest|odo:<run>`), period, weekday, timestamp and screenshot (`ev: blocked` in the trace, records in `<run>/blocked.json`).
- The next pulse side-steps to the first offset in 0, ±45, ±90, ±135, 180 that is not blocked.
- A record is only a hint. It is honoured only while place and period match and it is under 300 s old (`BLOCK_REVERIFY_S`). After that the direction is tried again. A pulse that moves in that bearing deletes the record (`ev: blocker_gone`). Records over 1800 s old are dropped (`BLOCK_TTL_S`).
- Odometry is relative to the start of each run, so records do not carry over to a new visit. Re-use across visits would need a global map position (for example Bagel's map locator) and must still be checked by moving.
- The period was read live: **`澄辉坪[凌晨]`, 星期三** (`nav2/trace.jsonl` `ev: period`).
- **Not yet tested live:** no blocked pulse happened in nav1 or nav2. The blocked pulses in face1 and face2 come from the earlier fixed-escape version, before the memory existed.

## 4. Rerun commands
Python: `PY=/Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python`, run from the worktree root.
```bash
# single observation (marker, pin, cone heading, minimap target)
$PY .od-test/nav_trace/camera_nav.py look <run>
# camera calibration: triples x0 y0 dx; MCP drag (CAM_TOOL=touch_drag to reproduce the failure)
$PY .od-test/nav_trace/camera_nav.py calib <run> 885 459 150 1035 459 -150 930 459 60 990 459 -60
# pure face-then-forward (face1); stops after 4 pulses without progress
$PY -u .od-test/nav_trace/camera_nav.py face <run> 30 25
# face-then-forward with fixed escape list (face2)
ESCAPE=45,135,0,180,270 $PY -u .od-test/nav_trace/camera_nav.py face <run> 30 18
# camera untouched + side-step memory + period read (nav1/nav2); FACE=1 adds camera facing
STOP_DIST=3 NOPROG_MAX=6 $PY -u .od-test/nav_trace/camera_nav.py nav <run> <max_pulses> <max_cam>
```
Tunables (environment variables): `DRAG_SLOPE` (0.57), `DRAG_DEAD` (27), `MIN_DRAG` (65), `MARKER_PX_PER_DEG` (19.5), `FACE_ITERS` (2), `OFFS`, `READ_PERIOD` (1), `BLOCK_REVERIFY_S`, `BLOCK_TTL_S`.

## 5. Recommended next steps
1. Navigator: use MCP `drag` (or `flick_camera` in-process) at y=459, centred on x=960. Treat each drag as an attempt that may not register, and re-measure.
2. Combine: face the target when more than 5 m away. On a blocked pulse, side-step (period-keyed hints as above). Within 5 m, stop turning and use short 0.25 s pulses.
3. Stop on any name plate containing the target name (`狛野真斗`), not an exact match.
4. Add a feet-zone rule: when the marker is within about 150 px of FEET (960,820), use the minimap bearing instead of the screen vector.
