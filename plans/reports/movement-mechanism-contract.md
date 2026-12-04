# Movement mechanism contract — 2026-12-04

Scope: offline implementation only. No game, OD, MCP or `/tmp/mcp_call.sh` was touched. `.od-test` was read-only evidence.

## API and files

Created:

- `knock_knock_mac/quest/route.py`: `RouteDot`, `RouteTarget`, `find_route_dots`, `order_chain`, `lookahead`, `PX_PER_M=5.3`.
- `knock_knock_mac/quest/blocked.py`: `BlockedMemory`, `BlockKey`, 45° world-sector ordering.
- `knock_knock_mac/quest/camera.py`: `camera_dx_for_degrees`, `facing_error_deg` and live-calibrated constants.
- `tests/test_quest_route.py`, `tests/test_quest_blocked.py`, `tests/test_quest_camera.py`, `tests/test_quest_hud_layout.py`.
- `plans/reports/movement-mechanism-contract.md`.

Modified:

- `knock_knock_mac/quest/minimap.py`: `HudLayout`, `MINIMAP_RECTS`, `detect_hud_layout`, layout-aware `crop_minimap`/`as_minimap`.
- `knock_knock_mac/quest/navigator.py`: opt-in route lookahead, blocked memory, camera-facing telemetry/action path, nameplate containment support.
- `knock_knock_mac/quest/ports.py`: optional `camera_drag`.
- `knock_knock_mac/quest/adapter.py`: camera drag implementation.
- `knock_knock_mac/quest/focus.py`: nameplate text may contain the NPC name instead of requiring exact equality.
- `knock_knock_mac/quest/clock.py`: public `period_from_location_text` helper.
- `knock_knock_mac/quest/chain.py`, `config.py`, `app.py`: config plumbing for the navigation flags.
- `knock_knock_mac/quest/runner.py`, `runlog.py`: pass through and log the optional camera-drag port.
- `docs/gameplay/knock-knock.md`.

## Flags and defaults

Always on:

- HUD layout detection/crop correction. This is the main bug fix and has no opt-out.

Default off (previous behaviour preserved):

- `NavConfig.use_route_dots` / config key `nav_route_dots`
- `NavConfig.use_blocked_memory` / config key `nav_blocked_memory`
- `NavConfig.use_camera_face` / config key `nav_camera_face`

## Proof level

| Feature | Level | Evidence / limit |
|---|---|---|
| NORMAL vs ACCOMPANY minimap rects | PROVEN-OFFLINE | Real local frames L01/L15/N15 vs L05/L10/L11/N02..N05/N10/N11 classify correctly; synthetic orange-arrow test included. |
| No 180° flip after correct crop | PROVEN-OFFLINE on saved crops | roof7 local crops give consecutive heading deltas <90° in the regression test. The earlier cone-ambiguity explanation is superseded. |
| Route dot extraction and scale | PROVEN-OFFLINE for extraction; scale measured but biased | H/S/V and sizes from research report; `PX_PER_M=5.3` measured on 57 roof frames but affected by upper-level 3D distance. Route use in navigation is LIVE-UNVERIFIED. |
| Stair branch preference | HYPOTHESIS / synthetic only | Implementer exposed optional marker-aware branch cost. Only two live crops informed the idea; no live navigation proof. |
| BlockedMemory sector ordering/expiry | PROVEN-OFFLINE for logic | Unit tests cover expiry, retest, all-blocked fallback and period-key separation. Live obstacle usefulness is LIVE-UNVERIFIED. |
| Camera drag | LIVE-OBSERVED, integration LIVE-UNVERIFIED | Owner/live report says `drag` works and `touch_drag` does not. In-process `ZPcController`/`PcControllerBase` exposes `drag_to(end,start=...,duration=...)`; adapter uses `controller.drag_to(end,start=Point(960,459),duration=0.2)`. No live plugin run yet. |
| Nameplate containment | PROVEN-OFFLINE only for pure matching tests; live effect unverified | Exact-match requirement was relaxed as requested. |
| Player-facing arrow tip | UNRELIABLE, not implemented | See below. |

## Player-facing extra

Owner fact accepted: orange arrow tip is body facing; yellow cone is camera field of view. I attempted a strict orange-core/farthest-vertex calibration on the seven `init7` minimap fixtures. A reading was produced for 7/7 crops, but the resulting farthest-point angles did not track cone heading or expected motion in a stable way (examples: farthest angle about 267°/310°/317° while cone readings were about 30°/35°/51°). The strict blob is small and the “farthest pixel” is dominated by shape aliasing, not reliably by the tip. Therefore `player_facing` was **not added**; adding it now would create misleading telemetry. No navigator decision uses it.

## Simplifications chosen where the brief left details open

- `BlockKey.quest_step` currently uses `profile.event_id`; `period=None` and `cell=(0,0)` in the navigator. The pure memory supports full keys, but the navigator does not yet estimate world cells or read live period during navigation.
- Soft priors are in-memory only because the existing run-log API has no suitable persistent blocked-direction store.
- Route stair branching accepts an optional marker position even though the public signature keeps `stair_flag` as requested; without marker position it cannot know which branch ends at the avatar.
- Feet-zone rule is conservative: inside the zone the navigator simply does not camera-turn and continues using minimap bearing.
- Ordinary-NPC waiting logic was not broadened; existing scripted/invited-agent wait behaviour remains unchanged.

## Contradictions / evidence mismatches

- Earlier report `nav-heading-analysis-261204.md` blamed cone front/back ambiguity. The newer authoritative evidence disproved that as the main cause: the wrong HUD rect was the main bug. This implementation follows the newer evidence.
- Roof crops in `.od-test` are raw 350×320 HUD regions, not direct 201×201 minimap inputs. Tests reconstruct the NORMAL rect from them; this is documented in tests.

## Exact live checks still needed

1. With `nav_route_dots=false` first, run one normal-world navigation and confirm no 180° heading flips in the run log.
2. Enable `nav_route_dots` and compare path choice at the coffee-roof stair fork against the previous local minimum.
3. Enable `nav_blocked_memory`, deliberately hit a wall/NPC/object, and verify side-step ordering plus retest after six pulses.
4. Enable `nav_camera_face` only after confirming the in-process `drag_to` reaches PlayCover reliably; count successful camera rotations vs attempts.
5. Capture frames where body facing and camera heading differ by a large known angle; use them to design a better arrow-tip segmentation before adding `player_facing`.
