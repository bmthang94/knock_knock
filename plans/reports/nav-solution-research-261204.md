# Navigation solution research — 2026-12-04

Scope: research only. I sent no game input and did not use OD, MCP, port 23001 or `/tmp/mcp_call.sh`. Everything below comes from saved traces and crops: `.od-test/nav_trace/roof1..9` (264 crops of 350×320 px at `(1450..1800, 100..420)`) and `tests/fixtures/quest/{minimap,frames}`. The screen-only traces (`lucia1`, `zd1..3`, `scr1..2`, `roof10..11`) have no minimap crops. Scratch scripts and overlays are in `/tmp/navres/`, outside the repo. This report is the only file created in the repo.

Proof levels: **PROVEN-OFFLINE** = measured here on saved data. **OBSERVED** = I looked at the image. **REPORTED** = stated in earlier reports or by the owner. **HYPOTHESIS** = not tested.

## 0. Main finding: the minimap crop is wrong outside Accompany mode, and that causes the 180° "flip"

- **PROVEN-OFFLINE.** The minimap sits in a different place in the two HUD layouts. I measured the centroid of the orange player arrow in the full 1920×1080 frame:
  - Normal world HUD, including `[信赖]` schedule events: arrow at **(1603, 283)**. Sources: all 264 roof crops (x range 1600–1605), plus `frames/L01`, `L15` and `N15` at (1602, 286).
  - `邀约同行 ACCOMPANY` HUD: arrow at **(1668, 284)**. Sources: 121 fixture crops (x range 1667–1672), plus `frames/L05`, `L10`, `L11`, `N02..N05`, `N10` and `N11`.
- `MINIMAP_RECT = (1552,153,1762,408)` was calibrated only on Accompany frames (`/tmp/navres/hud_compare.png` shows the green rect over both HUDs).
  - In the normal HUD the player ends up at about x=47 in the 201 px frame instead of (113,102).
  - So `camera_heading` reads the 23/28 px rings about 55 px away from the player, mostly over the gold coffee-cup icon. `shift.measure` also misses its centre mask and includes the area outside the disc.
- **Re-measured with the rect shifted by −66 px, `(1486,153,1696,408)`, read with `center=PLAYER_CENTER`:**

| run | old rect: consecutive near-180° jumps | fixed rect: readings, near-180° jumps, mean |Δ| |
|---|---|---|
| roof6 | 21/29 | 30/30, 0, 20.1° |
| roof7 | 13/20 | 21/21, 0, 21.1° |
| roof8 | 4/10 | 11/11, 0, 18.2° |

- **`shift.measure` on look→pulse→look triples (roof1–8):**
  - roof5–8 with the old rect: 63 ambiguous, 34 still, 1 moved.
  - roof5–8 with the fixed rect: 77 moved, 21 still, **0 ambiguous**.
  - roof1–8 with the fixed rect: 150 pulses moved.
- **Motion heading against the cone heading.** For those 150 pulses I compared `theta_move − phi` with `camera_heading` read before the pulse:
  - median error **6.1°**, p90 36.6°;
  - 129/150 within 30°;
  - **0/150 at 150° or more**.

  This confirms the joystick convention used in `follow2`/`follow3`: phi is counter-clockwise from screen-up, and world direction = heading + phi. Run detail: roof1 35 moved (median 5.3°), roof3 31 (2.9°), roof6 29 (6.4°), roof7 20 (5.8°), roof8 10 (5.4°). roof4 had only 7 moved and 32 still (median 41.8°; mostly against a wall). roof2 gave no usable moved pairs; I did not look into why.
- **The cone itself is stable.** Mean |Δ| of about 20° between frames is real camera drift after pulses: `h_post − h_pre` was often 10–25°.
- **Minor, PROVEN-OFFLINE:** the minimap disc is not round in the frame. Rim radius is about 113–115 px horizontally and 127–128 px vertically, a ratio of 0.89. The 210×255→201×201 resize over-corrects to about 1.08, which can skew angles by roughly 4° or less.

The earlier claim that the cone/ring is front-back ambiguous (`nav-heading-analysis-261204.md`) is therefore superseded. The estimator was sampling the wrong place. With the right crop, the raw heading is usable and motion is only a cross-check.

## 1. Signal quality (all from saved crops)

### Purple route dots

| Item | Value | Level |
|---|---|---|
| Hue | OpenCV H = 143–144 (88% of dot pixels). A 125–127 tail belongs to the lavender "W" icon. Use H 136..152, S≥60, V≥70. | PROVEN-OFFLINE |
| Size | Component area median 46 px (p5 10, p95 62) in screen px; width and height 4–12 px | PROVEN-OFFLINE |
| Count | 4–18 dots per frame, median 11; 0 of 264 roof crops had no dots | PROVEN-OFFLINE |
| Spacing | Nearest-neighbour distance is bimodal: about 15 px (one dot step, about 2.8 m) and about 7.5 px (doubled dots) | PROVEN-OFFLINE |
| Doubled dots | Pairs less than 10 px apart. In roof1/001_p0 and roof7/000 they sit on a short side run that goes out and comes back the same way. This looks like the stair leg and the upper-level leg overlapping in top view (`/tmp/navres/z_r1.png`, `z_r7.png`). | OBSERVED |
| Doubled dots as a stair signal | Frames with doubled dots: 27/48 with elevation `up`, 39/55 `unknown`, 20/160 with no elevation logged, 15/121 in Accompany ground fixtures. The fixture hits are false positives (avatar-ring fragments, icons). | HYPOTHESIS |
| Branch trap | At the junction one branch runs straight down to the avatar. That branch is the **upper-level** leg. Following "the dot closest to the marker" or "the straight marker bearing" there gives exactly the rooftop local minimum. The other branch (left run, off the disc in roof1) leads to the stairs. | OBSERVED (2 crops); its generality is HYPOTHESIS |
| Heading | The dots **do not** resolve heading: they are drawn in the same north-up map frame as the marker. They resolve the **goal bearing**. Heading is fixed by the crop fix in §0, with `theta_move − phi` as a cross-check. | PROVEN-OFFLINE (by §0) |

### Scale

- **5.3 px/m** median (p10–p90 4.8–5.4), in screen px with x-normalised radius. Measured on 57 roof frames where the avatar is inside the disc and the distance is 12–18 m.
- The avatar clamps at about 96–100 px, so the disc shows about **18–19 m**.
- This value is biased because the targets are on a higher level and the label is a 3D distance; the linear fit has a +21 px intercept.
- The prototype found 5.9–6.0 raw px/m on the ground.
- So one dot step is about 2.8 m, a wall line (3 px) is about 0.6 m, and a 0.4 s pulse moved 14–17 px (about 3 m) in roof5.

### Boundary lines

The owner fact (authoritative): lines mark the **edge of the walkable area**, everything inside is walkable, and stairs are **not** drawn.

- **Thresholds (PROVEN-OFFLINE):** S≤45 and V 80–175 inside the disc, excluding the signal button. Lines are about 3 px wide at V 100–115; the hatched floor is V of about 40. On the 8 crops I viewed (`/tmp/navres/occ_a.png`, `hat_a.png`) the line mask follows the drawn outlines cleanly (OBSERVED).
- **Free space by flood fill (PROVEN-OFFLINE):**
  - With lines as barriers (dilated by 1 px), the region holding the player covers a median 0.67 of the disc (p10 0.59, p90 0.82) on roof crops. Visually it leaks across both sides of several outlines. Lines are broken by icons, the player arrow, the avatar, dots drawn on top of lines and the disc rim.
  - The 3 dots nearest the player were inside the player's region in 264/264 roof crops and 102/102 fixtures.
  - 15/264 roof crops had at least one route dot outside the region. These are candidate stair crossings or segmentation errors; no labels exist to tell them apart.
- **Failure modes:**
  1. **The yellow cone** brightens floor and lines in the direction the camera faces (where we usually walk). A "dark hatched floor" rule then cuts the free space in half (OBSERVED in roof7 and roof9). Cone pixels (H 14–34) must count as floor.
  2. **Icons** (coffee cup, W, the avatar, the orange arrow, the signal button) punch holes in lines. Treat them as unknown and passable, so the map leaks there.
  3. **Out-of-bounds areas** are semi-transparent and show the game world behind. A bright daytime scene can pass the line threshold, as in the false wall blob top-left in roof9/000.
  4. **Stairs are invisible.** A target on another level lies beyond a boundary with no drawn connection, so A* to the marker either fails or slips through a leak.
  5. **Small obstacles** such as kiosks, railings, pillars and flower stands are not drawn as boundaries, so A* cannot see them. The kiosk block in `block_probe` is REPORTED as an obstacle, but I could not confirm whether it is drawn.

## 2. Ranked approaches

| Rank | Approach | Required inputs | Failure modes | Proven vs hypothesis |
|---|---|---|---|---|
| **1** | **D. Hybrid (recommended):** three layers (§3). G: HUD-mode crop, route-dot pure pursuit, cone heading checked against measured motion, short-range A* on boundary lines only around blocked sectors, `前往` as first leg and reset. L: a reactive layer driven by measured displacement (backoff, side-step around; blocked directions kept as hints keyed by place and period, with expiry, re-verified by moving; waiting only for the invited agent). I: a separate interaction-readiness goal (target label with `◀▶` on 2 frames, plus the button template). | All existing signals plus HUD-mode crop detection | NPCs, bins and posts are not on the minimap (handled by layer L); wrong branch at stairs; route dots missing near the target; another NPC stealing focus | Parts proven: crop fix, heading, shift, dot extraction, `前往`, label interaction. **Hypothesis:** that the combination reaches the rooftop and gets around the 真斗 alcove. |
| 2 | **A. Route-dot follower alone** (calibrated heading, look-ahead dot about 30 px ≈ 5 m along the chain) | Fixed crop, dots, heading | Branch choice at overlapping legs; dots hidden under icons/the arrow; small obstacles; no plan when blocked | Inputs PROVEN-OFFLINE. Whether it beats the screen-space follower on stairs is HYPOTHESIS: the route visibly leads to the stairs in roof1 and roof7, but this was never run with a correct heading. |
| 3 | **C. Repeated `前往` plus a short local search** | Tracker tap, map button | Stops 1.5–5 m short, at a door recess, or 9.4 m short behind a lock shop; unknown whether a second tap improves things; opens the map (state risk) | First-leg behaviour REPORTED in 3 observations. Repeat benefit unknown. |
| 4 | **E. Occupancy grid + A*** from the boundary lines (player at the centre, goal = look-ahead dot, never the marker when elevation is UP) | Line mask, cone mask, icon mask, scale | Flood fill leaks (player region is a median 0.67 of the disc); cone; invisible stairs; invisible kiosks and railings; transparent out-of-bounds areas | Line extraction PROVEN-OFFLINE (looks clean). Closure **not reliable**. Useful as a local aid (corners, alcove mouths) between route dots, not as the planner. |
| 5 | **B. Turn the camera to put the target at screen centre, then walk forward** | A camera-turn gesture | `touch_drag` is "press, then move", so the camera does not turn reliably. `flick_camera` needs a virtual HID client inside the same process, and MCP has no such tool. Walking forward does not handle walls. | Blocked (REPORTED in the prototype report). Not tested. |
| 6 | Current screen-space follower (`follow_screen.py`) | OCR text position | Local minima at walls, stairs and alcoves (roof10/11, zd3 stuck at 15.7 m) | PROVEN failing in traces; fine on open ground only. |

## 3. Recommended algorithm (testable offline)

Owner facts (authoritative):
- The minimap shows only **static** boundaries. NPCs, bins, lamp posts and stools are not drawn.
- Being close on the minimap does **not** mean the player can interact; two NPCs can stand in the way.
- NPCs and objects that stand still are solid. Ordinary NPCs do not walk around **within a time period**. The only characters that move are the invited Trust agents (e.g. 南宫羽, 卢西娅).
- **Correction:** objects and some civilian NPCs appear at random or at set times of day (凌晨 / 上午 / 下午 / 夜晚). A blocker set seen on one visit may not hold on the next.

Consequences:
- A blocker that is standing there now cannot be walked through. Waiting does not help (except for the invited agent), so side-step or go around.
- Remembered blocked directions are **hints with expiry**, keyed by place **and** time period. They are always re-verified by actually moving, never treated as a permanent map.

So the plan uses the minimap as the **global route** only and adds two separate layers:

| Layer | Question it answers | Signals | Proof level |
|---|---|---|---|
| G. Global route | "Which way, in world terms?" | Fixed-rect minimap, route-dot chain, `camera_heading`, the `前往` reset | Inputs PROVEN-OFFLINE (§0–1) |
| L. Local reactive | "Did that pulse actually move me, and if not, what now?" | `shift.measure` on every pulse, plus change in distance text | Displacement PROVEN-OFFLINE (150 moved / 0 ambiguous with the fixed rect). Escape policy is HYPOTHESIS, borrowed from OD's `LostVoidMoveByDet.get_out_of_stuck`: back off, side-step alternating left/right with growing hold, then forward, at most 12 tries (that code is keyboard/Windows; here the same moves are joystick pulses). **No timed expiry for ordinary blockers.** Blocks are stored per location (below). |
| I. Interaction goal | "Can I press interact now?" — separate from "arrived" | Target nameplate OCR with `◀▶` arrows (`focus.label_has_arrows` = ARROWS on 2 consecutive frames), plus the `interact_ready` button template | PROVEN in prior runs: clicks with a PLAIN label failed 2/2 (Nangong, marker 9.3 px away); with ARROWS it worked 1/1. Lucia's bed only worked with `…床 ◀`. The button template scores 0.97 even without focus, so it is necessary but not sufficient (`focus.py` docstring). |

```text
rect = locate_minimap(frame)                                 # normal (1486,153,1696,408) or Accompany MINIMAP_RECT, by arrow centroid
loop until dialogue | non-world screen | timeout:
  obs = observe(frame, rect)        # P, h (cone, motion-checked), chain, marker, elev, dist, labels+FocusState
  if can_click_interact(frame, focus_history[target]): click(1577,803); continue      # goal I, not "arrived"
  if wrong_focus(obs): b = side_step_away_from(obs.focused_label_x); goto PULSE           # another NPC/cat holds focus
  if near(obs):                                              # dist<=4 m or |marker-P|<=20 px: route done; aim at the label
      b = h + label_screen_angle(obs.target_label) if obs.target_label else sweep_next(±45,±90,±135)
  else:
      wp = lookahead(obs.chain, 30px, prev_bearing, stair_flag=(elev==UP))  # goal G
      b = bearing(P, wp) if not memory.hard_blocked(key(obs), bearing(P, wp)) else astar_step_or_free_sector(obs, wp, order=memory.prior(key(obs)))
  PULSE: phi = wrap(b - h); pulse(phi, hold); post = capture(); s = shift.measure(pre, post)
  if MOVED(s): h_motion = theta_move(s) - phi; memory.clear(key(obs), world_sector(theta_move(s))); fails = 0
  elif blocker_is_invited_agent(obs): wait(1.0); fails += 0.5     # only invited agents move; ordinary NPCs stay put within a period
  else: memory.hard_block(key(obs), world_sector(b)); fails += 1  # blocker present now: go around; hint only, expires
  if fails in (2, 4): backoff(phi=180, hold=0.5) then side(+90/-90 alternating, hold=0.3*fails)  # layer L
  if fails >= 8: tap tracker (219,222) -> 前往 (1739,858); clear memory; fails = 0
```

### Blocked-direction memory: hints keyed by place and time period, with expiry

- **What is stored:** world-frame 45° sectors (north-up minimap bearings), never joystick angles. The camera drifts about 20° per pulse, so a joystick angle points somewhere different each time.
- **Key:** `(quest step, time period, place cell)`.
  - **Quest step:** the tracker text.
  - **Time period:** taken from the location line, e.g. `六分街[凌晨]`; the existing `_BRACKET_RE` in `clock.py` matches it.
    - `clock.read_hud` gives only weekday and AM/PM, which is not enough to tell the period apart.
    - If the period cannot be read, use `None`, and such entries never outlive the current run.
  - **Place cell:** depends on who the target is.
    - Ordinary-NPC target: `(distance text in 1 m cells, minimap bearing to the marker in 30° cells)`.
    - Invited-agent target, which may walk: position worked out from summed `shift.measure` since the last `前往`.
- **Two strengths:**

| Strength | Where | Meaning | How long it lasts |
|---|---|---|---|
| Hard block (observed now) | Current run, same period | "I pushed this way here and did not move" | Until it is re-tested by moving, or after about 6 later pulses taken elsewhere. Wiped on any period change, scene load or `前往`. |
| Soft prior (learned) | Persisted per (quest step, period, cell) in the run log | "This sector was blocked on earlier visits" | Only changes the **order** sectors are tried in; never skips one. Each new visit re-confirms or clears it. Drop it after N visits with no confirmation (e.g. 2), or when the cell has not been seen for a few runs. |

- **Re-verification is mandatory:**
  - A hard block may be retried once after the player has moved at least one dot step away and come back.
  - If every sector at a cell is blocked by memory, ignore the memory and probe in the normal order.
  - The final "give up" decision is based only on pulses sent in the current visit, never on remembered blocks.
- **What persisting buys:** fewer wasted first pulses at known spots (e.g. the 不掩 doorway at a given period). It does not buy a guaranteed path.
- **Proof level:** the premises (solid when present, ordinary NPCs not moving within a period, spawns depending on period or random) are owner facts. The key, the expiry numbers and the benefit of persisting are HYPOTHESIS.
  - The key needs the distance OCR to be stable to ±0.5 m. Earlier reports show OCR dropping digits (`18.3m` read as `3.3m`), so reject any distance jump larger than one pulse of movement (about 3 m).
  - The period-from-location-line reading was seen once (`六分街[凌晨]`) and is not proven to appear in every HUD.

The escape rules (wrong focus, backoff/side-step, invited-agent wait) are HYPOTHESIS. The prototype logs show side-steps sometimes work: a right-step escaped the kiosk after the forward pulses stalled, and a −45° step produced the arrows. They also show they sometimes fail: left-step 0/2.

Stair rule (HYPOTHESIS, keep behind a flag): when elevation is UP and the chain branches, follow the branch that does **not** end at the avatar (the doubled-dot run, or the branch leaving the disc).

### Screen-side blocker cues (cheap first)

| Cue | Cost | What it tells | Level |
|---|---|---|---|
| Minimap shift is STILL after a pulse | Already computed | Something blocks the commanded direction (static or dynamic) | PROVEN measurable (roof4: 32 still / 39 pulses) |
| Distance text and target label position unchanged | OCR already run | Same as above; works when the minimap route has ended | PROVEN measurable in traces (zd3 stuck at 15.7 m for many frames) |
| Another nameplate holds `◀▶` (wrong focus) | OCR + `label_has_arrows` on every name | An NPC or animal is nearer or more in front than the target. Side-step or back off; never click. | Cue exists: the stray click on cat 小黑 started its dialogue. Using it as a blocker signal is HYPOTHESIS. |
| Blocker or target is the invited agent (its nameplate is near the screen centre or the feet, and its name matches the profile) | OCR already run | Only this character moves; wait about 1 s or side-step. Every other blocker is static, so never wait for it. | Owner fact plus HYPOTHESIS for detecting it on screen |
| Frame difference / "body in front" crop around the feet (960,820) | One `absdiff` | Weak; the camera and the character animate constantly | HYPOTHESIS, low value |
| YOLO | — | **No world-NPC/person detector exists in OD.** Models in `assets/models` are `flash_classifier` (none/red/yellow), `hollow_zero_event` and `lost_void_det` (Lost Void icons: `感叹号`, `距离`, battles…). None detect city NPCs, bins or posts. A new detector needs a dataset and training, so it is not cheap. | PROVEN by listing `labels.csv` |

Recommendation: use displacement and focus labels only. Skip visual obstacle detection.

### Live measurements still needed (small and cheap)

1. **No input:** one normal-HUD and one Accompany-HUD full frame today. Confirms the two rects and checks for a third layout.
2. **No input:** 3 still frames in the normal HUD. Corrected `camera_heading` spread should be ≤8°.
3. Four short pulses (phi = 0/90/180/−90) on open ground through the real code path: compare `theta_move − phi` with `h`.
4. **Rooftop junction:** one capture with no input, then up to 10 route pulses with the stair flag on and off.
5. **真斗 / 不掩 alcove:** 2 minimap captures at the stuck spot (the zd traces have no crops).
6. **Same-level target:** 5 frames of (distance, marker px) between 3 and 15 m, for an unbiased px/m value.
7. **One `前往` re-tap** from a stuck point.
8. **Readiness near a crowd:** 3 frames next to a target with other NPCs around. Record every nameplate and its FocusState, then try one ±45° side-step. This measures whether the wrong-focus cue appears and whether a side-step moves focus to the target.
9. **Key stability:** at one stuck spot, take 3 frames (no input) and read the distance text, the marker bearing and the location-line period (`[凌晨]` etc.). Distance and bearing should repeat within 0.5 m and 15°, and the period should be readable. This validates the `(period, cell)` key. Optionally, revisit the same spot in another period and note whether the blocker is still there; that tests how much the soft prior is worth.

## 4. Offline test plan (not written yet)

1. **`locate_minimap`.** Use `frames/L01`, `L15`, `N15` (normal) and `L05`, `L10`, `L11`, `N02..N05`, `N10`, `N11` (Accompany). Expected arrow position is (1603, 283) ± 4 px or (1668, 284) ± 4 px. Also check that every 350×320 roof crop maps to the normal rect.
2. **Heading regression.** On roof5–8 crops with the fixed rect: no consecutive jump of 150° or more, at least 95% non-None readings, mean |Δ| ≤ 25°. Add one test that pins the old-rect failure (≥ 1/3 near-180° jumps) so nobody "fixes" back to `MINIMAP_RECT`.
3. **Motion consistency.** Replay roof1–8 look→pulse→look triples (convert `ang` to phi with −90 for roof1–4):
   - `classify_move` gives ≤5% ambiguous;
   - |theta − phi − h| has a median ≤ 10°;
   - at least 80% are within 30°;
   - none are at 150° or more.
4. **`route_dots`.** Hand-label dot centres on about 10 crops: roof1/001_p0, roof7/000, roof9/000, roof5/030, roof5/010, `marker_elev_path_16m`, `marker_avatar_up_arrow_ground_crop`, `marker_elev_stairwell_3p2m`, `block2_log_05_pre`, plus one `lucia_nav_log_*`. Targets: recall ≥ 90%, ≤ 1 false positive per crop, and the "W" icon excluded.
5. **`order_chain` / `lookahead`.** In roof1/001_p0 and roof7/000 the look-ahead bearing must point along the route leg leaving the player: south-west then west in roof1, south in roof7. With the stair flag on and elevation UP, it must pick the left run, not the avatar branch. Mark that case xfail until live measurement 4 confirms it.
6. **`boundary_mask`.** Hand-label line masks on 6 crops (3 with the cone over the lines). Line IoU ≥ 0.7; the cone must not create walls; icons must not create walls.
7. **`astar_first_step`.** First, synthetic grids: corridor, dead-end alcove, gap. Then real crops: the path from P to the next dot must never cross line pixels. When the goal is beyond a closed boundary (other level), return None so control falls back to dot following. Extend `tests/sim_world.py` with drawn boundaries, a hidden stair edge and a hidden kiosk so the full loop runs deterministically, including blocked-sector memory and the `前往` reset.
8. **Scale.** Regression on roof traces: px/m in 4.5–6.5, and clamp radius 94–102 px.
9. **Interaction readiness (layer I).** Use `tests/fixtures/quest/focus`:
   - `arrows_*` → ARROWS;
   - `plain_*` and `absent_*` → not clickable, even though the button template matches;
   - `can_click_interact` needs ARROWS on 2 frames.

   Add a case where a non-target name has arrows and the target is PLAIN: expect "wrong focus", no click. This needs one new fixture from live measurement 8.
10. **Reactive layer (layer L) in `tests/sim_world.py`.**
    - Add **static** disc obstacles ("NPCs") and boxes (bins, kiosks) that the minimap does not show.
    - Assert the controller side-steps or goes round them, never waits for them, and never clicks while the label is PLAIN.
    - Add a single moving obstacle tagged as the invited agent; only that one may trigger the 1 s wait.
    - Same period, same cell: a hard-blocked sector is not retried until the player has moved one dot step away, or the block has expired.
    - Spawn/despawn by period: the obstacle exists only in 夜晚. A soft prior learned at 夜晚 must only reorder the sectors at 上午, never skip one, and the controller must walk straight through.
    - All sectors blocked by memory: the controller ignores memory and probes.
    - Period change, scene load or `前往`: hard blocks are wiped.
    - A soft prior with 2 visits and no confirmation is dropped.
    - Check the `前往` reset after 8 failures.
11. **Replay.** Use roof4 (32 still / 39 pulses): the reactive layer must trigger backoff/side-step on the 2nd and 4th consecutive STILL pulse.

## Honest limits

- Every live claim that "this reaches the NPC" is still a hypothesis. The offline proofs cover the inputs only: crop, heading, shift and dots.
- There are no ground-truth labels for dots, lines or the walkable area. The thresholds come from 264 + 121 crops I inspected visually.
- The doubled-dot stair signature rests on 2 clear crops and has false positives in Accompany fixtures.
- None of the Lucia or 真斗 traces has minimap crops, so the alcove case is untested for minimap-based methods.
- Blockers that are not on the minimap (NPCs, bins, posts) cannot be seen by any existing detector. Layer L finds each one with a failed pulse. Memory only reorders later attempts, because blockers can spawn by period or at random.
