# Movement mechanism live validation — 2026-12-04

Status: **BLOCKED before meaningful navigation**. MCP was used only through `/tmp/mcp_call.sh`; OD/config/git were not touched. Game was left on `大世界-普通`.

## Harness

Created `.od-test/nav_trace/live_nav_harness.py`.

It builds `QuestPorts` directly from MCP:

- screenshot: `capture_game_screen` PNG -> `cv2.imread`
- OCR: `analyze_screen`; boxes converted to centre-based OCR mappings accepted by `build_observation`
- joystick: `touch_drag` from `(381,779)`
- camera drag: MCP `drag` from `(960,459)` to `(960+dx,459)`, duration 0.2
- click port deliberately hard-disabled so the Navigator cannot click interact
- safety monitor stops input if the screen is not `大世界-普通` and clicks `(116,55)` once

The synthetic profile uses NPC/name `比利` and tracker anchor `和比利交谈`. Because this is a main-quest world target rather than a Trust companion, the harness injects only the observation wrapper that marks the world as navigable; movement, heading, minimap, shift, route/blocked/camera logic still come from the real plugin Navigator.

## What happened

Initial screen: `大世界-普通`, tracker `和比利交谈`, no visible distance text. A five-pulse R1 smoke run was started:

```bash
/Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python \
  .od-test/nav_trace/live_nav_harness.py r1_test r1 5
```

Result:

```json
{"status":"lost_target","reason":"lost_target","pulses":0,"elapsed":1.9,"wall":19.294,"note":"marker_absent","signals":[]}
```

Evidence: `.od-test/nav_trace/live_harness/r1_test/trace.jsonl` and captured frames there.

Because no distance text was visible, the permitted tracker/前往 leg was attempted once. The first prescribed pair opened the quest details `菜单`; the visible `前往` button was then clicked once. After loading, the game returned to `大世界-普通`, but the tracker still showed `和比利交谈` / `[点击]前往任务目标` and no distance text appeared.

Current minimap evidence after the leg:

- HUD layout detection: `HudLayout.NORMAL` — the new HUD fix correctly identified the normal HUD.
- cone heading was readable: about `92.33°` with `PLAYER_CENTER`.
- plugin `find_marker`: `None`.
- visual inspection: no purple route dots and no violet companion/avatar marker. There is an orange/red circular main-quest-looking marker essentially at the player position, but the plugin Navigator's marker perception is violet Trust-quest marker detection and does not support that marker type.
- OCR contained no distance text and no `比利` nameplate.

Therefore R1 could not even start movement: the Navigator honestly reported `LOST_TARGET/marker_absent` with zero joystick pulses. Running R2/R3 unchanged would only repeat the same zero-pulse result because route dots, blocked memory and camera facing are downstream of having a target marker.

## Key facts

1. The corrected NORMAL HUD layout was detected correctly live.
2. `camera_heading` was readable live on the corrected NORMAL crop.
3. The plugin Navigator fail-safe worked: no target marker ⇒ zero movement pulses, no interaction click.
4. The chosen Billy main-quest target is not perceptible to the plugin's companion violet-marker navigation perception in the current state.
5. No meaningful R1/R2/R3 movement comparison was possible; this single blocker is environmental/perceptual, not evidence for or against the new movement flags.

## No plugin code changes

No `knock_knock_mac/quest/*` production code was changed during this live validation, so the previous full-suite result remains applicable: `1081 passed`. The only repo additions are this report and the harness under `.od-test/nav_trace/live_nav_harness.py` (`.od-test` is scratch evidence space).

## Exact rerun commands

Once Billy actually shows a supported target marker/route (or a companion quest target is available):

```bash
cd /Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben
PY=/Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python
$PY .od-test/nav_trace/live_nav_harness.py r1_live r1 70
$PY .od-test/nav_trace/live_nav_harness.py r2_live r2 70
$PY .od-test/nav_trace/live_nav_harness.py r3_live r3 70
```

Do not run R2/R3 after an arrival; inspect `trace.jsonl` first and never interact with Billy unless explicitly approved.

## Ben / 吟游唱针 live validation and urgent stop — 2026-12-04 evening

Target: Ben Trust schedule event `唱针和鱼子酱罐头`, tracker `和本在『吟游唱针』见面`, period 下午, weekday 星期四. MCP only; no OD/config/git operations. Runs were stopped when the owner reported repeated pass-through of an interactable Ben.

### Observation before movement

Saved under `.od-test/nav_trace/live_harness/ben_obs/`:

- `frame.png`, `minimap_raw.png`, `minimap_201.png`: before the 前往 leg, no supported marker/route.
- `frame_after_go.png`, `minimap_after_go_raw.png`, `minimap_after_go_201.png`: after using the quest-details 前往 once.
- `repositioned.png`, `repositioned_minimap.png`, `repositioned_mini.png`: after manually stepping back to create separation.
- `marker_zoom.png`, `ben_avatar_zoom.png`, `nangong_avatar_zoom.png`: zoomed evidence crops.

Initial post-前往 minimap did **not** show the expected continuous violet ring. After stepping back, it showed a circular beige bear-face avatar at the lower-right of the player with only sparse purple ring pixels, an orange gear-like objective icon near the disc edge, and no usable purple dotted chain (0–2 isolated detections, not a route). HUD layout was correctly `NORMAL`; heading was readable.

### Plugin bugs found and fixed

1. **Ben avatar marker unsupported.** `find_marker` only read the older saturated-purple star/ring. Ben's bear-face circular avatar had only sparse purple ring pixels. Added a conservative fallback: grayscale Hough circle plus at least 8 purple pixels in the ring annulus. Regression fixture `tests/fixtures/quest/minimap/ben_record_store_avatar.png`; negative tests ensure the player-arrow false circle in no-marker frames does not match. An earlier broader pale-purple fallback was deliberately removed because it could confuse non-target circular shop/NPC icons with the target.
2. **Ben's one-character plate was too loose.** Containment matching made `本月上新` a false positive for `本`. One-character names are now exact after arrow stripping; multi-character names retain containment.
3. **Near plate outside the search band.** In `.od-test/nav_trace/live_harness/r1_live/frame_0021.png`, OCR plate `本` was at `(640,169)`, but `LABEL_RECT` began at y=220, so `find_label` returned absent. The search band now starts at y=120 and explicitly excludes the upper-left tracker region.
4. **One-character glyph width below the text-cluster minimum.** The plate glyph cluster was 17 px wide versus the previous 20 px minimum, causing `AMBIGUOUS` even after the band fix. One-character names now use a 12 px minimum. The masked regression fixture `tests/fixtures/quest/focus/ben_nameplate_arrows_masked.png` now reads `ARROWS`.

### What happened in each run

- **R1 (`r1_live`)**: one movement pulse, then `lost_target/marker_absent`. Pulse log: heading `275°`, target bearing `356.35°`, joystick phi `81.35°`, measured shift `13.91 px`, measured movement direction `342.48°`, state `moved`. The run physically reached Ben: `frame_0021.png` shows Ben immediately beside the player, plate `◀ 本 ▶` at about `(640,169)`, and the interact button visually bright. Nevertheless the pre-fix focus pipeline returned ABSENT/AMBIGUOUS because of the y=220 band and one-character width/matching problems. The exact arrival decision is `navigator.py` lines 260–262: two consecutive `FocusState.ARROWS` plus `can_click` are required. With no valid label state, `rd.label_present` was false; once the marker disappeared/overlapped, lines 281–283 counted lost rounds and raised `LOST_TARGET`.
- **R2 (`r2b_live`)**: after the fixes, one forward pulse and correct `FOCUSED`. Pulse log: heading `283.5°`, target bearing `285.98°`, phi `2.48°`, movement `40.74 px` at `289.02°`. This validates the fixed arrival path in one anecdotal close-range case.
- **R3 (`r3_live`)**: started with camera flag on, sent one near-forward joystick pulse at 21:51:50, then was terminated immediately when the owner instructed stop. No camera drag occurred. It had no final result because termination was external. Current position was left near Ben.

### Why the player moved instead of interacting

- The Navigator itself **never clicks interact**; it only reports `FOCUSED`. The old harness hard-disabled all clicks (`live_nav_harness.py` lines around 108–111) because the earlier brief forbade interaction. Thus even a correct `FOCUSED` result would not have started dialogue in R1/R2.
- In R1 it did not even report `FOCUSED`: the plate was visibly correct, but the focus code rejected it before the two-consecutive-frame rule was reached. The two-frame rule at `navigator.py:260` was not the root cause; it never got valid ARROWS states.
- Distance was not the blocker in the clear R1 frame: no `Xm` OCR was present, but Ben is visually adjacent and the plate/button are present. There is no separate `STOP_DIST` check; arrival is label arrows on two frames plus interact-template readiness (`focus.py:243-248`).
- The `x 860..1160` range from the older live prototype is not plugin law. The plugin uses `LABEL_RECT`; the actual Ben plate x=640 would have been outside that older prototype range but is valid in the plugin after the fix.
- The interact button template is a necessary condition but is not proof by itself: `interact_match` scores high even when the button is merely present. Visual comparison shows the R1 button bright/white, while the current post-stop button is grey/dim.

### Harness policy update

`.od-test/nav_trace/live_nav_harness.py` now implements the owner's new policy: if a future run finishes with Navigator status `FOCUSED`, it clicks `(1577,803)` exactly once and then stops; it never runs dialogue. No further run was launched after the urgent stop.

### Current game state

Game is on `大世界-普通`. The player is standing on the crosswalk directly in front of the 吟游唱针/record-store entrance, facing the storefront and Ben. Ben is immediately ahead but largely occluded behind the player model. A purple objective pin is overhead. No clearly readable `◀本▶` plate is visible/OCRed in the current frame; the right-side interact control is visible but grey/dim rather than bright.

### Honest comparison caveat

These are single close-range anecdotal runs. R1 proves the perception bug and that one joystick pulse moved as measured; R2 proves the fixed close-range arrival path once. They do **not** prove route-dot lookahead, blocked-memory escape, or camera-facing. Those remain effectively live-unverified.
