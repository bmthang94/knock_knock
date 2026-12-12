# Nangong Yu 同行任务插件实机观察（2026-12-06）

范围：南宫羽 Type B companion 卡 `nangong_tycoon`「大富翁南宫羽」(Tycoon Nangong Yu)。本文只记录 live run、OCR log 和 owner 截图中已经核实的事实；离线结果与实机已验证结果分开写。

## Status

南宫羽的主线 companion quest 已经通过 plugin 实机跑完：`ee4b6701` 完成 approach、dialogue、`自由同行` (free companion)、退出 HUD、退出面板和 `确认` (Confirm)。run 最后在退出后的黑屏传送帧上停在 `unexpected_screen`；该黑屏问题已在 `96f5ce1` 修复并通过离线测试，但尚未再做一次修复后的实机运行。

owner 在 2026-12-06 日常重置后的截图证实：MESSAGE tab 中南宫羽卡显示 `[已办]大富翁南宫羽`，消息卡显示 `委托已完成` (Commission completed)。因此游戏侧任务完成已验证；plugin 自己的 progress 仍停在未 finalize 的 `exit` checkpoint。

## Run timeline

| run | live 结果 | 对应处理 |
|---|---|---|
| `32800591` | `lost_target`；相邻 NPC 挡住 marker。 | `2c745a9` 修复。 |
| `eb2adf34` / `10cf05a2` | 在 `approach_1` / `approach_2` `focus_exhausted`；玩家已靠近 NPC，但 nameplate 没有 side arrows。 | 引出近距离 facing 调查。 |
| `c06cb436` | 16 pulses 后 `focus_exhausted`。log 在 pulses=4 已有连续两轮 ARROWS，但 marker 推导的 facing error 为 17.4°，超过 12°，旧代码否决 stop。 | `d28d5a3`：连续两轮稳定 ARROWS + `can_click` 现在无条件视为“近且面向”的游戏内真值；ARROWS 已显示时不再发送 face/servo pulse。 |
| `ee4b6701` | 第一次通过 plugin 跑完整条主线：`approach_2` 用 2 pulses 后 `focused`（1 个 `face` moved，1 个 `focus_a`），在 `(1577,803)` 点击一次 interact，完成全部 dialogue，进入 `自由同行`，点击 exit HUD、退出面板按钮和 `确认`。 | 末尾黑屏由 `96f5ce1` 处理。 |

`ee4b6701` 末尾问题：点击 `确认` 后游戏传送/切场景时给出完全黑的 1920×1080 帧（max pixel 0）。`screens.py` 将该帧分类为 UNKNOWN，post-confirm wait loop 因此返回 `unexpected_screen`。`96f5ce1` 只在 post-confirm wait loop 内把 fully black UNKNOWN 当作 transient loading，仍受 `loading_timeout_s` 限制；非黑 UNKNOWN 仍然停止。同一提交还把 `_finalize` 前收集的 warning（例如 `WAIT_LOADING`）合并进最终 `RunResult`。这些是离线验证的代码事实，修复后的实机 rerun 尚未做。

## Player-facing 与近距离对齐

`bde97f0` 增加了 `player_facing`：在 minimap 中央玩家箭头上做旋转模板匹配，5°步进。+10° calibration offset 是经验值。离线结果：

- 22 个 moved fixtures：median absolute error 18.4°，19/22 在 30°内，最大误差 36.9°。
- 422 帧直线接近 capture：422/422 都有读数，静止时没有 flicker。

同一提交还加入只在 PLAIN 状态运行的近距离对齐：marker 距离至少 6 px 且 facing error 超过 12° 时发 face pulse；marker 太近/重叠时用 nameplate x 做 servo，x > 1100 用 `phi=-90`，x < 950 用 `phi=+90`，每次 navigate 最多 6 次，edge guard 为 x 在 320–1400 内。

保留的限制：

- servo 方向符号**没有实机验证**；`ee4b6701` 没有发生 servo pulse。
- 在 `c06cb436` 移动中，visual facing 读数曾在不同 round 间从 20°跳到 350°；目前只有静止时较可信，不能当作已经可靠的移动中控制信号。
- 用 422 帧离线 replay 的“距离 + facing”predicate confusion matrix 很差：TP 136、FN 269、FP 2、TN 15。原因是近距离 marker 几何会畸变；该 predicate 不是、也不能当作 click gate。

## Nangong profile evidence

`ee4b6701` 中实际选择并记录的选项包括：

```text
今天有什么计划？
那就出发吧
合伙人?
南宫想用这个换取协助?
南宫经常做这种事？
```

对应 checkpoint step ids：

```text
opening_depart
opening_plan
partner_answer
exchange_answer
often_answer
main_done=True
```

## Trust toast evidence

Trust toast 首次在 live 中被观察到；证据在 OD OCR log，不是单独的 JSONL event：

- 10:10:37 dialogue 中 OCR 到 `信赖度提升` (Trust increased)。
- 10:11:16 进入 `自由同行` 时 OCR 到 `信赖度大幅提升` (Trust greatly increased)。

`trust_seen=True` 在 free_walk transition 的 checkpoint 中持久化。确切是哪一帧第一次把 boolean 置真没有单独事件记录。

## MESSAGE tab verification after daily reset

owner 在 2026-12-06 游戏日常重置后的截图中确认：

- Nangong card: `[已办]大富翁南宫羽`。
- message card: `大富翁南宫羽` / `委托已完成`。
- Nangong invitation 是 2026-12-05 发出的；quest 是 2026-12-06 reset 后完成的。
- 早前已完成但仍可见的旧卡包括 Remiel `[已办]直到海水变蓝`、Lucia `[已办]特供食谱`；Ben 显示 `[图片]`。
- CONTACTS tab 显示 `剩余邀约 3/3`，说明 invitation count 会按日重置。
- Nangong contact card 有带圆环的 smiley icon；没有评估圆环是否已满，因此不知道是否存在 Nangong Trust-rank 任务。

Plugin 当前不会显式选择 MESSAGE tab。

## Still open

- `nangong_tycoon` 的 plugin progress 仍是 persisted state `exit`、`main_done=True`、`trust_seen=True`，尚未 finalize。按代码阅读（不是测试），下一次 plugin 在 plain world 启动会走 `_finalize` 写成 `COMPLETED`，不会重新邀请 Nangong；之后外层 multi-quest loop 继续。
- `96f5ce1` 的黑屏修复尚未做修复后的实机 rerun。
- Lucia 还没有 live plugin run。
- Type A schedule-trust 任务未做。
- Trust-rank / smiley 任务未做。
- deliberate interruption/resume test 未做。
- servo sign calibration 未做。
- `nav_blocked_memory` 未做实机验证。
- Remiel second pass planned next.
