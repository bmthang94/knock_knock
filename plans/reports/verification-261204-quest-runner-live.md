# Phase 9 live verification: quest runner (partial)

Date: 2026-12-04. Status: DONE_WITH_CONCERNS (setup, dry-run, perception probe, and one manually driven Nangong Yu quest observed; the plugin quest-only run itself was NOT executed live).

## Setup facts (verified)
- OD scanner skips symlinked plugin dirs (`application_factory_manager.py:188`). The plugin is copied with `.od-test/sync_plugin_to_od.sh` (rsync worktree `knock_knock_mac` to `plugins/knock_knock_bmthang94/knock_knock_mac`). Backup of the original main package: `~/.local/share/od-plugins-inactive/knock_knock_mac.main-pkg-20261204`.
- Plugin config is read once on first Run after OD starts and cached. Changing `config/01/one_dragon/knock_knock_mac.yml` needs a restart (Plugins-page Refresh untested). Original config: `~/.local/share/od-plugins-inactive/knock_knock_mac.yml.before-quest-20261204`.
- `quest_dry_run` and `quest_perception_probe` cannot both be on (settings conflict).
- zzz_od MCP (port 23001) works from the GUI-started server: `click_game`, `touch_drag`, `analyze_screen`, `capture_game_screen`, `run_standalone_app` all worked (`pc_alt: false`).

## Dry-run (run 5b86e205, card screen)
- Plugin classified `card`, first input `dry_run_first_input`, no input sent.
- Dry-run does not report profile matching. Card title `羽毛和太阳一起落下` differs from bundled `nangong_yu` profile `card_title` `大富翁南宫羽` (so a real run would be expected to skip with `skipped_no_profile`; not run).

## Perception probes
- Runs a16055df, 7dbd9f7d, 052e9ff9 (world). Camera heading tracked camera-only rotation (135 to 347 deg, shift 0). Walking frames mostly `still`/`ambiguous` (2.4 s sampling, correlation 0.06-0.24): not usable to calibrate the 3 px threshold. No quest marker seen while no task was tracked.

## Manually driven Nangong Yu quest `羽毛和太阳一起落下` (MCP + helper scripts, not the plugin runner)
1. Card (type B: `赴约对象` two portraits, button `开始邀约同行`) -> click button (1154,767) -> confirm dialog `是否向南宫羽发出邀约同行？` (取消 811,648 / 确认 1149,648; no cost text) -> companion world, tracker `和南宫羽在『绮梦度假村』见面`.
2. Navigation: 29 joystick pulses (greedy minimap-marker loop, `.od-test/nav_nangong2/greedy_nav.py`), through stairs, Mirage Aquarium hall and street; many blocked/off-axis pulses before heading estimate converged. NPC label `南宫羽` reached.
3. Interact button (1577,803) started dialogue; false-positive label hits (label not near screen center, no interaction) did not start dialogue until label center x was about 880-1120.
4. Dialogue 1 (choice: `当心楼梯哦` / `别着凉啦`, picked first). Then NPC walked away (scripted); tracker unchanged; second approach (about 4 min incl. pillar obstruction, marker lost near NPC, then label hit).
5. Dialogue 2: 5 choices, all picked first option, no cost text anywhere: `当心楼梯哦`; `这个时候就别想工作的事啦`; `什么好慢？` (options `嗯?` / `什么好慢？`; second picked); `大海也会有自己的烦恼`; `许多人为了那个「瞬间」而来`; `喜欢这场演出吗？`. One black intertitle card `太阳完全沉入了海中，天边只余一抹残红。` needed a click at (960,540).
6. After dialogue: tracker became `自由同行`. Trust toast was NOT observed (not seen in later frames). HUD exit (397,92) -> panel `退出同行` (981,730) -> confirm `是否结束与南宫羽的同行邀约？` (确认 1149,648) -> loading -> world.
7. Knock Knock chat tab shows `[已办]羽毛和太阳一起` and `委托已完成` for Nangong Yu; `剩余邀约 2/3` (starting the companion did not change the counter beyond the earlier invite).

## Concerns
- The plugin quest runner was not run live (no matching profile; hand-driven instead). Phase 9 quest-only verification of the runner is still open.
- Trust toast not observed; completion detected by `自由同行` and later `[已办]`.
- Navigator needs: marker lost when near NPC, pillar obstruction, scripted NPC walk-away second approach, interaction-zone check (label x 880-1120), interact click at (1577,803).
- Choices were all first-option; no preferred-answer evidence.
- Frames (UID masked in `.od-test/quest_live/nangong_feather/`, 116 files) are ours; `.debug/zzz_od_mcp/screenshot/*.png` are NOT masked.
- No commit or push. Plugin config currently has `quest_runner_enabled: true`, `quest_dry_run: true`, `quest_perception_probe: false`.
