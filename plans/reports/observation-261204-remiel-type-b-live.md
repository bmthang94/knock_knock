# Observation 2026-12-04: Remiel `[待办]直到海水变蓝` (Type B companion card, manual MCP run)

Plugin runner NOT used; MCP clicks + the live navigation harness. Invited by the owner (card showed `开始邀约同行`, two `赴约对象` portraits).

## Flow
1. KK card `开始邀约同行` (1154,830) -> prompt `是否向蕾米埃尔·丹发出邀约同行？` -> `确认` (1149,648) -> black card `和蕾米埃尔在厄匹斯港见面了` (click centre/» at (957,594)) -> world with `邀约同行 ACCOMPANY` HUD, tracker `和蕾米埃尔在『厄匹斯港』见面`.
2. Remiel stood right behind the player at the TATER KING fry stand; interact (1577,803) opened dialogue. Choices (first option each): `啊？我明明特意提前赶到的`; `如果天上都是你这样的海鸥`; `你赢了`. Ends `好啦，站在堤坝上可听不清海浪声，我们离海面更近些吧。` Remiel then walked off (target 16-21 m away, pier entrance with `垂钓赛场` / `禁止墙行` sign).
3. The player was blocked by a table/railing; the owner moved the player next to Remiel; the second dialogue auto-opened. Choices (first option): `因为怕水?`; `抱歉，我不该带你来的`; `你真的很喜欢大海呢`; `澄澈大海`. Ended with `海边果然还是需要阳光啊，这样才更有浪漫的氛围吧？`. No money text.
4. Tracker became `自由同行` (free companion). Exit: HUD return arrow (397,92) -> `ACCOMPANY LOG` panel -> `退出同行` (981,730) -> `是否结束与蕾米埃尔·丹的同行邀约？` -> `确认` (1149,648) -> world, tracker `和比利交谈`.
5. KK: `剩余邀约0/3`; Remiel card `[已办]直到海水变蓝`, `委托已完成`; Remiel shows `忙碌`.

## Bugs found
- Navigator ended `unsafe_screen: dialogue` after 1 pulse while the frame was plain world with the Accompany HUD: the top-left `NE` logo sometimes renders as a different glyph during animation and the screen classifier rejects the frame. Needs a debounce/second look before UNSAFE_SCREEN.
- The generic dialogue loop treated the stall `MENU` overlay as a choice and clicked it (no effect seen); fixed in the scratch loop.
- Facing step (commit f2295ac) never ran live: Remiel's dialogue auto-opened on approach.
- Free-companion exit worked through the HUD arrow + `退出同行` + confirm.
