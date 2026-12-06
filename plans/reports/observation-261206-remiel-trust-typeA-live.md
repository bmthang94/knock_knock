# Remiel Trust-rank Type A manual flow observation (2026-12-06)

范围：owner 手动完成蕾米埃尔 Trust-rank 任务 `[信赖]传奇的日常`（实际画面标题为「传奇的日常」），本地连续截图 754 帧（约 2.4 fps）只作离线证据；完整原帧不进入仓库。本文区分“帧中直接可见”和“未被 capture 证明”的内容。Plugin 没有参与这次操作，也没有实现该流程。

## Fixture evidence

已加入 960×540、遮挡右下角 UID 的小图（均在约 250 KB 内）：

- `tests/fixtures/quest/frames/T01_schedule_list_trust_legend_daily.png` — 日程列表，`[信赖]传奇的日常` 高亮。
- `tests/fixtures/quest/frames/T02_map_goto_scott_outpost.png` — Scott Outpost 地图和 `前往` 按钮。
- `tests/fixtures/quest/frames/T03_skip_story_confirm.png` — 跳过剧情确认框。
- `tests/fixtures/quest/frames/T04_trust_rewards_claim.png` — `信赖奖励` 面板，第一行有 `领取`。
- `tests/fixtures/quest/frames/T05_rewards_obtained_confirm.png` — `获得` 奖励弹窗和 `确认`。
- `tests/fixtures/quest/frames/T06_close_friend_companion.png` — 解锁后的 `密友同行` 画面。

## Timeline verified from frames

| frames | verified observation |
|---|---|
| 001–565 | 录像店世界待机。HUD objective 为 `和蕾米埃尔对话 [点击]前往任务目标`。capture 开始前 owner 显然已经接取/追踪任务。 |
| 576–581 | Schedule 画面，顶部 tab 为 `推送 / 情报板 / 日程`，`日程` active。左侧 `[信赖]传奇的日常` 粉色高亮；详情标题 `传奇的日常`，objective `和蕾米埃尔对话`，描述 `蕾米埃尔似乎遇到了一些事情…上去问问发生了什么吧。`；底部有前往箭头和 `停止追踪`。 |
| 586–591 | `斯科特前哨站 / SCOTT OUTPOST` 地图，右侧详情 `传奇的日常`，底部 `停止追踪` 和 `前往`。 |
| 596–601 | 黑/灰 `NOW LOADING` 空心字 loading。 |
| 606–626 | 到达 Scott Outpost 世界。HUD 仍是 `和蕾米埃尔对话`；蕾米埃尔 nameplate 带紫色星标，和一名男性 NPC 站在一起；owner 用 joystick 走近，屏幕可见虚拟摇杆。 |
| 631–641 | 剧情 dialogue，speaker `神气的调查员`，台词 `今天的风儿，甚是喧嚣啊。` |
| 646 | 弹窗 `是否跳过「传奇的日常」的剧情?`，按钮 `取消 / 确认`。owner 是否按下 `确认` 没有直接 capture 到；651 已经是 dimmed world。 |
| 656–661 | 回到世界。顶部绿色 banner 显示 `信赖度等阶提升`，下方英文 `Good job!`。HUD objectives 同时显示 `和比利交谈` 和带绿色勾的 `和蕾米埃尔对话`。 |
| 666–671 | Schedule 画面改显示另一个追踪条目（主线第三季第五章相关）。 |
| 676–681, 696 | Knock Knock CONTACTS，Remiel selected，名片 `蕾米埃尔·丹`；smiley+ring icon 变绿，按钮为 `邀约` 和 `密友同行`。 |
| 686–691 | `信赖奖励` 面板。第一行 `提升信赖至「友好」可领取，并开启密友同行`，奖励 20 菲林 / 5000 丁尼 / 3 进阶流明芯片，右侧 `领取`；第二行 `提升信赖至「亲近」可领取`，奖励 30 / 1 / 10000，右侧 `未完成`；第三行开头可见 `提升信赖至「信赖」可领取`。691 第一行变为已领取后的灰态。 |
| 689 | `获得` 弹窗显示 20 菲林、5000 丁尼、3 进阶流明芯片，底部 `确认`。 |
| 701–706 | `密友同行` 画面：Remiel 坐在高处的插画，左上标题 `密友同行`；右下 `赴约对象:` 有两个头像和 `开始同行`。toast-like 台词并非 701 已有：701 未显示，703–706 顶部右侧显示 `哎呀，不小心被你抓住了呢。` |
| 711–754 | 回到 Scott Outpost 世界。 |

## Type A Trust flow observed once

这次手动流程的实际顺序是：

1. 在 Schedule 的 `日程` tab 选择 `[信赖]传奇的日常`。
2. 从详情进入地图，点 `前往`。
3. 经过 `NOW LOADING` 到 Scott Outpost。
4. 手动走到带紫色星标的蕾米埃尔并触发 dialogue/cutscene。
5. 出现可选的剧情跳过确认框 `取消 / 确认`；是否实际确认跳过未知。
6. 世界中出现绿色 `信赖度等阶提升 / Good job!` banner，任务 objective 打勾。
7. 在 Knock Knock 打开 `信赖奖励`，第一行 `友好` reward 变为 `领取`。
8. 领取后出现 `获得` popup，点 `确认`。
9. Remiel contact card 出现 `密友同行`，进入后可见 `开始同行` 和双人 `赴约对象:` selector。

## Unknown / not proven by this capture

- `加入日程`、时段选择和 `查看日程` 没有 capture；任务在 capture 开始前已经被追踪。
- Trust ring 满时任务是否自动追踪未知。
- Trust rank-up 的精确触发帧未知；只能确认 656 已出现 rank-up banner。
- owner 是否按下跳过剧情的 `确认` 未知。
- 升级前后 smiley ring 的完整程度没有被可靠评估。
- `密友同行` 的 `开始同行` 没有在本 capture 中执行。
- Plugin 对该 Type A / Trust-rank 流程尚未实现；以上只是手动流程证据。

## Type A branch needs

只列需要的画面/节点类别，不展开设计：

- `SCHEDULE_LIST`
- `MAP_GOTO`
- `SKIP_CONFIRM`
- `TRUST_REWARD_PANEL`
- `REWARD_POPUP`
- `CLOSE_FRIEND_COMPANION`

## Differences from the first-pass timeline notes

- 任务名在画面中是 `[信赖]传奇的日常` / `传奇的日常`，比简写 `[信赖]传奇日常` 多一个「的」。
- 绿色 banner 的准确文字是 `信赖度等阶提升`，小字是 `Good job!`；不是普通的 `信赖度提升` toast。
- `密友同行` 的台词在 701 尚未出现；703–706 才可见 `哎呀，不小心被你抓住了呢。`。
- 奖励面板第三行可见的是 `提升信赖至「信赖」可领取`，不是另一行 `友好`。

## Owner clarifications (2026-12-06, after the capture)

Provided by the owner from game knowledge; not re-observed in frames unless noted.

- Trigger: on the same day the invitation (companion) quest is completed and fills the Trust ring, `[信赖]传奇的日常` appears automatically in the Inter-Knot (绳网) schedule (日程) and is tracked. It does not appear in the Knock Knock UI. So `加入日程` / time-of-day selection are not needed for this task. (Consistent with the capture: the task was already tracked and shown in the HUD when recording started.)
- Skip: the story skip is `菜单` (top-right during story) -> first entry `跳过` -> `确认`. Confirmed by a public guide (https://app.3dmgame.com/gl/513107.html) and by frame 636 (the `菜单` button is visible top-right). The owner remembers the skip only passes segments that do not force a choice; the guide does not state this, so treat it as unverified. Whether the skip was confirmed in this run is still not captured.
- Type B = companion-card flow (`开始邀约同行`, immediate route start, `赴约对象:` portraits). Type A = legacy schedule flow (`加入日程`, time-of-day selection, `查看日程`). The Trust task is a schedule task but needs no join step.
