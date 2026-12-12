# Remiel 同行任务插件实机观察（2026-12-05）

范围：蕾米埃尔 Type B 卡「直到海水变蓝」，通过 OD GUI 真实运行。本文只记录当天观察到的事实和对应修复提交；不把未直接读到的游戏状态当作事实。

## Status

一天内的最终结果：一张 Remiel Type B 卡已经通过 plugin 完成到 `pending_verify`；约 16:45 在 Knock Knock 的 MESSAGE tab 直接 OCR 到 `[已办]直到海水变蓝`。Type A、其他角色、camera-drag、blocked-memory 和 deliberate interrupt resume test 仍未验证或未启用。

## 运行与修复时间线

| 运行 / 提交 | 观察结果 | 处理 |
|---|---|---|
| `d1fedd32` | 通过卡片邀约后停止：确认后的空白过渡帧被当成异常；档案也缺少到达幕间证据。 | `4d1ee95` 修复。 |
| — | 中断恢复时锁状态处理不正确。 | `01624ff` 修复 resume lock。 |
| `3f46a552` | 选项文字被 OCR 横向拆成碎片，选项无法匹配。 | `7660f26` 合并同一行碎片。 |
| `17f5a868` | 点击 guard 对目标文字可见性的判断过严。 | `06ae079` 修复。 |
| `680bbbd1` | 一个选项行只有省略号/空行；同时遇到繁体 OCR 变体 `你貶了` / `你贏了`。 | `63428f4` 修复。 |
| `5a0c19f0` | Accompany 世界里的码头标牌文字被当成底部对话文本，导航误判为对话并停止。 | `38a2cb7` 修复。 |
| `4438043b` | 小地图把暗色残环当作目标 marker；橙色招牌也使 HUD layout 检测返回 UNKNOWN。 | `00a7bb1` 修复 marker / HUD；`7a7eb1a` 给导航脉冲日志加标签。 |
| `be5e59dd` | 导航受阻；这轮暴露了需要知道每个脉冲是否真的移动。 | `dd00bfb` 增加 pulse outcome 日志。 |
| `218de67b` | Navigator 64 次脉冲后到达蕾米埃尔；同时证实镜头朝向读数会约 180° 双稳态跳变。之后停在三选项 `clear_sea_choice`。 | `562991d` 稳定朝向读数，`1c4f06a` 修复 HUD layout，`cf20378` 支持三选项布局。 |
| `9b81f33c` | 完成全部 7 个选项并进入 free_walk；退出时把 HUD 左上角小字 `退出同行` 当成面板按钮，点击 `(395,31)`。 | `307f833` 要求退出按钮在面板区域且位置稳定。 |
| `6229bd63` | 面板按钮和确认按钮都点击正确，游戏确实退出同行；确认框消失后 Accompany Log 面板还残留一帧，被判成异常画面。 | 本次提交 `fix(knock-knock): tolerate lingering exit panel after confirm` 有界容忍该过渡画面。 |
| `e66dcd49` | 通过 finalize 路径写入 `pending_verify`；插件警告 `trust_not_observed`。之后 Knock Knock 读到 `剩余邀约2/3`，CONTACTS tab 的蕾米埃尔行是 `忙碌`，本轮结果为 `no_pending_card`。 | 无需再点击；结果符合“没有待办卡”。 |

## 16:45 补充核实

约 16:45 通过 MCP OCR 直接读到 Knock Knock 的 MESSAGE tab（左列表上方第二个 tab；CONTACTS 是第一个/电话图标 tab）：`蕾米埃尔` / `[已办]直到海水变蓝`，`南宫羽` / `[已办]羽毛和太阳一起`，`卢西娅` / `[已办]特供食谱`。CONTACTS tab 显示的是 `忙碌`/`在线` 状态；早前“`[已办]` 变回 `在线`”的记录是比较了两个不同 tab，属于错误结论。

## 明确未验证的事项

- 插件没有观察到 Trust toast，因此写入的是 `pending_verify` 而不是完全确认完成。
- 没有专门做 resume-after-interrupt 测试；只有运行过程中偶发中断后的附带恢复。
- `nav_camera_face` 的 camera-drag 从未在实机启用。
- blocked-memory 从未在实机启用。
- route dots 只在最后 4 轮启用（`nav_route_dots: true`）。
- 当天插件调试过程大约需要 13 次 OD 重启。

## 教训

- 选项 OCR 会在同一行内碎裂，必须按行合并，不能跨行猜。
- 选项布局不是只有两行：三选项布局有独立的顶部行，且空省略号行不能使整个选项页失效。
- OCR 会混出简体、繁体和近似错字，答案匹配要依靠已观察文本和归一化，不能按位置猜。
- 小地图里明亮的目标头像和暗色残环可能同时存在；仅凭圆形大小会选错 marker。
- 黄色 cone 的相机朝向读数在橙褐色地面上会约 180° 双稳态；宽黄色通道会被背景主导。
- `退出同行` 文字 alone 不能证明 Accompany Log 面板已经打开；必须用 `ACCOMPANYLOG` / `代理人是否跟随` 等结构证据。
- 确认退出后，面板短暂残留是正常过渡，不等于确认点击无效。
