# Task A (research only, NO game input): find a robust navigation solution

Use the `ak-ask` skill (invoke it first) to answer the question below with evidence. Worktree: /Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben. Python: /Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python. You MUST NOT touch the game, OD, MCP, port 23001, or run any script calling /tmp/mcp_call.sh (another session is using the game). Do not commit/push/reset. You may only create the report file named below.

## Question
In Zenless Zone Zero running on macOS through PlayCover (touch UI, virtual joystick via touch_drag from (381,779) radius ~80 px, hold 0.3-0.6 s; joystick is camera-relative; camera rotation is not yet used), how should an automation walk the player to a quest target (NPC) reliably, given obstacles (walls, railings, pillars, dead-end door alcoves), staircases, and the signals available?

## Signals available (all verified offline in this repo)
- OCR of the on-screen target label `N.Nm` (distance text) and its screen position; the target icon sits ~45 px left of the text; when the target is behind/offscreen the icon clamps to the screen edge.
- Minimap (crop region (1450..1800, 100..420) of the 1920x1080 frame): purple dotted route path leading from the player to the target, violet avatar marker at the target (clamped to the circle edge when far), yellow camera cone, orange player arrow. knock_knock_mac/quest/minimap.py has camera_heading, find_marker, read_marker_elevation (white UP arrow at the marker's lower right = target on a higher level; DOWN never seen), crop_minimap.
- Minimap shift between frames (knock_knock_mac/quest/shift.py `measure`).
- Game's own auto-travel: tapping the tracker line (219,222) then the map's `前往` button (1739,858) walks the player to a point near the target (not always the exact one; stops at e.g. a door recess or 1.5-5 m before).
- NPC interaction: nameplate label OCR near screen centre (x 860..1160), then click (1577,803).

## Known problems (evidence in .od-test/nav_trace/*/trace.jsonl and crops, plans/reports/nav-heading-analysis-261204.md, plans/reports/observation-261204-*.md)
- camera_heading flips ~180 degrees between frames; joystick direction = bearing - heading therefore oscillates.
- Screen-space follower (.od-test/nav_trace/follow_screen.py: vector from assumed feet (960,820) to the marker, stuck rotation offsets) works on open ground but gets stuck on walls, stairs, door alcoves (local minima). Examples: Nangong rooftop stairs (needed a human to walk to the stair base), Lucia's 真斗 target behind the 不掩 door alcove at ~15.7 m.
- No memory of blocked directions, no path planning, minimap route dots unused.

## Deliver (plans/reports/nav-solution-research-261204.md)
1. Ranked list of candidate approaches (at least: A. follow the purple route dots with a heading calibrated from measured motion; B. turn the camera so the target is at screen centre then walk forward; C. repeated `前往` auto-travel + short local search; D. hybrid), each with required inputs, failure modes, what is proven in this repo vs hypothesis.
2. Read the traces/crops yourself (view images) to check what the purple dots look like around the player, how reliably they can be extracted (colour thresholds, the dot spacing, the nearest-dot-ahead rule), and whether the route dots disambiguate the heading ambiguity.
3. A concrete recommended algorithm (<= 20 lines pseudo-code), unit-testable offline with the existing fixtures, with the exact measurements still needed from the live game (list them, small and cheap).
4. A proposed offline test plan using fixtures in tests/fixtures/quest/minimap and .od-test/nav_trace crops (do not write the tests now).
Report back with the file path, the recommendation in 5 lines, and proof levels. Be honest about hypotheses.
