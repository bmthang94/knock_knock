# Main-quest replay fixtures

These lossless crops and masked frames come from December 14, 2026 local
OneDragon captures of Billy's story objective. Full-size fixtures retain
only the minimap and, where needed, the tracker and nameplate regions; all
other pixels, including the UID region, are black. OCR centers in the tests
are transcribed from the screenshots.

| Fixture | Capture time | Evidence |
|---|---|---|
| `start`, `pre_pulse`, `post_pulse` | 12:15:28, 12:18:11, 12:18:16 | Ordinary world before and after a movement pulse |
| `arrows_dim`, `arrows_bright` | 12:19:40, 12:44:01 | Nameplate arrow pairs under different lighting |
| `plain` | 12:40:39 | Plain nameplate and tracker |
| `pinned`, `pinned_later` | 12:59:21, 12:59:44 | Orange ring overlaps the player near the window |
| `shop_minimap` | 12:11:55 | Orange shop icon without the story star |
| `ready_pose` | live harness run `story-nav-q1mk99tx`, `frame_0003` | Ready pose at the start of the click-enabled run: nameplate label `比利` at (1166, 220) per the run trace, dim arrow pair (ambiguous at the default level, ARROWS with `allow_dim_arrow`), interact template score 0.88036 at (1576, 801), inside marker at (116.5, 101.5). Keeps the tracker, minimap, nameplate and interact regions; OCR items are supplied by the tests. |

## Flicker fixtures

`flicker/dry_####.png` and `flicker/move_####.png` are 201x201 `as_minimap`
normalizations from the dry run story-nav-39wlghgv and movement-only run
story-nav-bsgsoiuw, respectively. The crops exclude the UID region.
The animated red halo around the story star lightens the ring's outer dark
outline and shifts the Hough fit. In close movement frames the player arrow
overlaps the ring, so its white wings inflate the white-pixel count. Both effects defeated the earlier
fixed dark-outline/white-trim thresholds while a real shop icon still fails
them (dense white trim adjacent to the ring, no yellow player-arrow center).
