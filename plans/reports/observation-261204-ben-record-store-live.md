# Observation 2026-12-04: Ben Trust upgrade `[信赖]唱针和鱼子酱罐头` -> `[信赖]「喵吉队长」` (manual MCP run)

Plugin runner not used. Invited by the owner beforehand (Type A schedule card); `剩余邀约` was 1/3 afterwards.

## Time / tracker
- Schedule entry tracked while period was 凌晨; tracker said `还不到时候，等到下午吧`. Switch Mode from 凌晨 offers `次日上午 / 次日下午 / 次日 夜晚 / 凌晨`; picking `次日下午` then `调整时段` (962,921) moved to `星期四 PM` and the entry survived. The Switch Mode screen reopens on its last tab (here 绳匠时装); click the `时段选择` tab (963,139) first.
- Owner fact: the game only has periods (no real day/hour); weekday label is cosmetic.

## Part 1: 吟游唱针 (record store)
- Ben stands in front of the store. The interact plate is `◀本▶` at y~169-190 (above the old LABEL_RECT) and the interact button only worked after small nudges; first plain label click did nothing.
- Dialogue (first option each): `是什么样的唱片？` | `原来音乐就是鱼子酱` | `「暴逆朋克」怎么样?` | `是一罐叛逆的鱼子酱吧？`. Ends with the headphone scene. Tracker then `找到本吧`.

## Part 2: 找到本吧 / 喵吉队长 (security bureau 光映广场分署)
- Ben was in another map. Reaching him: schedule screen (the HUD map button (1720,704) opens 情报板>日程) -> paper-plane button (221,918) opens the 光映广场 map with the quest card; `快捷导航` (1540,63) lists regions, tile `光映广场`, bottom row shows spots with the pink-purple pin (`喵吉长官`); click it -> `是否传送至该地点？` -> `确认` (1149,648) teleports next to the bureau. (Owner fact: pink-purple icon = teleport target.)
- Before that, `前往` did not move the player from a fence alley beside 车库; the owner said to interact with the fence (that moved the player behind it). Several runs of the navigator (R2, R3) ended `focus_exhausted` there.
- Near Ben the dialogue started by itself (no interact click needed; owner fact), because the player walked up to him.
- Dialogue (first option each): `怎么回事，本？` | `孩子们好像很崇拜你` | `可能是「白白」的那部分` | `不能勉强自己，本！` | `我可是带孩子的高手！` | `我是盗洞客，我证明是真的` | `竟然也会认错熊` | `快把那孩子打晕！`(single) | `本扮吉祥物真的很有一套`. Scene: Ben plays the mascot 喵吉长官 for kids at the bureau open day.
- Tracker afterwards `和比利交谈` (event finished).

## Trust reward
- Contact list needs scrolling (drag (420,820)->(420,420), ~15 steps) to reach `本·比格`; smiley (1478,505) opens `信赖奖励`; `亲近` row `可领取`; claimed (1261,452) then `确认` (980,776): 30 菲林 + `[契合]熊熊怒火` + 10000 丁尼. Row then `已领取`; `信赖` row `未完成`.

## Navigation findings (for the movement mechanism)
- Facing matters (owner): interact only works when the character faces the target (minimap arrow tip toward the target centre); near a target the player must turn to it, back/side-on does not work.
- Some targets auto-open the dialogue on approach.
- A target in another map must be reached through the map/teleport pin, not by walking.
