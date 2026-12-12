# Task B (live game, camera-turn experiment + implementation in .od-test)

You control the game through /tmp/mcp_call.sh. Usage: `/tmp/mcp_call.sh <tool> '<json args>' <timeout_seconds>`. Tools used so far: capture_game_screen (returns a PNG path in result.content[0].text), analyze_screen (OCR + screen names), click_game {x,y}, touch_drag {x1,y1,x2,y2,move_time,hold_time}. Coordinates are 1080p game coordinates. Parse JSON with python (see examples in .od-test/nav_trace/follow_screen.py and nav_trace.py). Worktree: /Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben. Python: /Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python. Do NOT commit/push/reset, do NOT edit knock_knock_mac/ or tests/ (write only under .od-test/nav_trace/ and the report below). Another session is doing offline research only; no one else uses the game now.

## Goal
Find out whether rotating the camera (so the quest target icon is near screen centre, then pushing the joystick straight up) navigates better than the current screen-space follower; implement the experiment as a script and report the measurements.

## What you must find out (live, small experiments, log every action to .od-test/nav_trace/<run>/trace.jsonl with timestamp, drag coordinates, hold time, distance text before/after, marker screen position before/after, screenshot path)
1. How to turn the camera on this PlayCover touch UI: probably a touch_drag on the empty right/centre part of the screen (e.g. start near (1300,500) and drag horizontally). Determine which start areas rotate the camera (not the joystick/buttons), the sign (drag right -> camera turns which way), and degrees-per-pixel (measure with the minimap yellow cone or by the shift of a landmark / target icon x position). Keep drags short first.
2. A closed loop `face_marker()`: read the target icon position (OCR distance text, icon ~45 px left of the text), compute horizontal offset from screen centre x=960, rotate the camera by the calibrated amount until |offset| < 120 px; then pulse the joystick straight up (381,699) with 0.5 s holds, re-measure, repeat; stop at distance <= 3 m or if no progress in 4 pulses (then report, do not loop forever).
3. Test it on the current live situation: quest tracker `和真斗对话` (Lucia chain), the player is near the 不掩 door alcove at ~15.7 m; target 真斗 is north (minimap marker at the top edge). Also record what happens near the staircase on the left. Compare with the old follower (.od-test/nav_trace/follow_screen.py): does facing the target first get the player out of the door alcove and up the stairs?

## Safety rules
- Never buy anything, never confirm payment, never start combat/minigames. If an unexpected menu opens, back out with click (116,55) and note it.
- Stop talking at NPCs only when the label `真斗` is at screen centre; do NOT interact with other NPCs/objects. If you reach 真斗 (label `真斗` centered 860..1160), STOP and report; do not start the dialogue (the lead will do it).
- Cap: at most 120 joystick pulses and 60 camera drags in total; report if the cap is reached.

## Deliver
- Script(s) in .od-test/nav_trace/ (e.g. camera_nav.py) and trace logs.
- Report plans/reports/nav-camera-turn-live-261204.md: the calibration numbers (drag start area, px per degree, sign), whether face-then-forward worked, where it failed, screenshots paths as evidence, and exact commands to rerun.
- Final answer: DONE / DONE_WITH_CONCERNS / BLOCKED with the 5 most important facts.
