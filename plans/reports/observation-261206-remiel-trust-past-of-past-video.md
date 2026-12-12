# Observation: Remiel Trust task 「过去的过去」 manual walk video (2026-12-06)

Source: `/Users/thangbui/Desktop/Screen Recording 2026-12-06 at 16.46.50.mov` (2346x1232, ~60s, 60fps, visible cursor/click ring).
Measurements: `/tmp/phase12b_measurements.md`; overlays `/tmp/phase12b_overlays/`. Crop y0=53, scale x0.8184/y0.9160 (non-uniform, matches OD's own stretch).

## Verified timeline (video seconds, ±0.5)

- 0-3 world in dark back room (minimap top-left; pink star/elevation ring at TOP EDGE of minimap)
- 4-5 schedule list; 6-8 map; 9 NOW LOADING
- 10-20 owner walks out of the dark room through a door on the LEFT into a green-tile room where Remiel stands
- 40-43 dialogue (speaker 蕾米埃尔, line 嗨，好久不见。), top-right button pill reads 菜单
- ~43 owner PRESSES AND HOLDS the top-right button: label changes 菜单→跳过 (yellow-green pill, OCR 跳过 centre (1736,74)); current segment skipped (black frame ~44), second cutscene 45-48 (blue-haired character)
- ~48 owner holds again; modal 是否跳过「过去的过去」的剧情？ with 取消/确认 at 49-50; 确认 pressed ~50
- 51-52 fade/black; 53 world in red-wall room, Remiel name tag
- 54-55 NEW notice popup: 蕾米埃尔已经可以为录像店进行宣传了 with a single 确认 button
- 56 item feed toast 丁尼 ×12500 (left side, c=(222,320))
- 58-60 HUD objectives updated: previous objective check-marked, new objectives 和比利交谈 / 和蕾米埃尔一起观看录像带

## Facts

- VERIFIED: skip is press-and-HOLD on the top-right pill. While held it shows 跳过 (yellow-green); at rest it shows 菜单. A single tap is UNVERIFIED — the existing trust_ui.STORY_MENU_BUTTON tap path may do nothing or open a menu instead of skipping.
- VERIFIED: after the skip a notice popup appears (single 确认, no 取消, no 获得 title). OCR reads only the body text; the 确认 button was not OCR-readable in the video; measured candidate centre (982,665) ±15 — needs live confirmation.
- VERIFIED: skip modal layout agrees with fixture skip_modal_A646 (title c=(956,492), 取消 c=(814,674)); existing SKIP_CONFIRM_BUTTON=(1150,676) consistent.
- New constants added: trust_ui.STORY_SKIP_HOLD=(1746,77) (held pill centre), NOTICE_CONFIRM=(982,665) (uncertain).
- Recognition added (commit 2881625): QuestScreen.NOTICE_POPUP + helpers notice_body_text / notice_confirm_visible / held_skip_visible / story_menu_visible. No runner behaviour changed.

## Hold capability (step 3, read-only findings)

- `pc_controller_base.py::click(pos, press_time=0.1, pc_alt)` — docstring: press_time>0 means press-and-hold for that many seconds (line ~238-295, mouse click held down). This is the simplest primitive for a hold-to-skip.
- `pc_controller_base.py::touch_drag_hold(start, end, move_time, hold_time)` — press at start, drag to end, keep holding hold_time, release. Used by the joystick. A hold with start==end is structurally a zero-distance drag + hold; plausible but UNVERIFIED for the hold-to-skip use.
- Safe QuestPorts addition (not implemented): `hold(x, y, seconds) -> bool` in quest/adapter.py calling controller.click(make_point(x,y), press_time=seconds) with is_stopped() fail-closed, mirroring click().

## Navigation analysis (step 4, read-only)

Run 599edc8c: 22 nav rounds / 22 intents, 19 counted pulses (primary moved 12, face still 3, probe still 3), nav_stop `no_net_progress`/`marker_distance_not_dropping`. The minimap marker distance stayed marker_distance_px 18.7-49.2 px, i.e. marker_distance_m 3.5-9.3 m — the target was metres away in the next room (NOT adjacent to the player), with the straight line blocked by the room wall; the marker hovered near the player on the minimap only because the rooms are small. Video: the correct path is out the LEFT door of the dark room, then into the green room. Focus state stayed absent (no nameplate through walls), so no FOCUSED/level-mismatch exit triggered.

Proposals (simplest first, not implemented):

1. Bounded sweep escape: when marker distance_m stays small (< ~10 m) with little change for N pulses AND net progress ~0, trigger existing 'sweep' nav_kind with a wider angle fan (e.g. ±150°) instead of repeating primary pulses. Evidence trigger: exactly this run's pattern. Test offline: SimWorld sealed-room-with-door scenario + run-log replay asserting a sweep pulse appears before no_net_progress.
2. Route dots: if nav_route_dots finds a door path polyline, follow it before giving up. Trigger: same stuck evidence + route dots present. Test: synthetic frame fixture with dots.
3. Elevation/edge-ring awareness: use quest/minimap.py read_marker_elevation/offscreen ring direction (pink star at minimap TOP EDGE here) to bias the sweep direction toward the ring. Trigger: marker kind edge/inside mismatch persisting. Test: replay with injected elevation reader fakes.

## Post-skip flow implications (for a future runner change, not implemented)

- After confirm-skip the runner must expect/close NOTICE_POPUP (click NOTICE_CONFIRM once, expect CARD-less world) before/while opening rewards; currently NOTICE_POPUP is an unexpected screen and the run would stop there.
- Skip input should be press-and-hold at STORY_SKIP_HOLD (~1-1.5s, unverified duration) rather than a tap at STORY_MENU_BUTTON.
