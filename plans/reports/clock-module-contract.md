# Game clock Stage 1 contract

日期：2026-12-04。范围：纯离线感知和计划；无点击、无 ports、无 runner/app/config 集成。

## 公开 API

`knock_knock_mac/quest/clock.py`：

- `Period`: `MORNING=上午`, `AFTERNOON=下午`, `NIGHT=夜晚`, `DAWN=凌晨`；未知统一用 `None`，不设 unknown 时段，避免猜测。
- `PeriodTile`: 时段磁贴，含 OCR 中心坐标和 `next_day`。
- `SwitchScreen`: 当前时段、地点行、磁贴、`adjust_xy`、`adjust_enabled=None`。
- `HudClock`: 星期与 AM/PM；不从 AM/PM 推 Period。
- `ChangeAction` / `ChangePlan`: `NOOP`、`CHANGE`、`UNKNOWN`；`day_effect_known` Stage 1 恒为 `False`。
- `read_switch_screen(observation)`: 三个页签同时存在才识别；当前时段只读地点行方括号；磁贴和按钮坐标全部来自 OCR。
- `read_hud(observation)`: 读取星期和 `AM/PM New Eridu`。
- `plan_change(current, required)`: 当前未知给 `UNKNOWN`；已在 required 给 `NOOP`；否则给第一个 required 的 `CHANGE`。

常量：`HUD_CLOCK_ICON=(396,92)`、`SWITCH_BACK_POINT=(116,55)`，均标记为 2026-12-04 实测且 Stage 1 未使用。

## 文件变化

- 新增 `knock_knock_mac/quest/clock.py`
- 新增 `tests/test_quest_clock.py`
- 修改 `knock_knock_mac/quest/observer.py`：让 OCR dict 也接受本次 fixture 的 `ocr` 键；`width/height` 行为不变。
- 新增 `docs/gameplay/game-clock.md`
- 修改 `docs/gameplay/knock-knock.md`：添加一行链接。

## 测试计数

- 基线：1049 passed。
- 新增专项测试后：`tests/test_quest_clock.py` 7 passed。
- 全量结果见本报告末尾/会话最终报告；预期 1056 passed。

## 明确未知

- 每个磁贴是否跨日历日，是否影响每日次数/刷新。
- `凌晨` 是当夜还是下一日历日。
- 其他当前时段下磁贴顺序、文字和 `次日` 前缀。
- `调整时段` 的可用条件；Stage 1 `adjust_enabled=None`。
- 其他时段 HUD 图标和 AM/PM 文案。
- 两个 Trust 事件的时段限制只来自单一米游社攻略，未实测。

## Stage 2 还需做

1. 点击流程：HUD 图标 → 识别时段界面 → 选目标磁贴 → 仅在按钮可用证据明确时点击 `调整时段` → 返回大世界，每步重新 OCR 验证。
2. 跨日风险闸门：任何可能跨日的目标默认禁止，除非玩家明确允许；记录可能重置每日限制的风险。
3. 配置开关默认关闭，例如 `quest_clock_change_enabled=False`。
4. runner 集成点：读取事件 profile 的 required periods 后，在邀约前判断/计划；未验证前只可 stop，不可自动改。
5. live 校准：四个当前时段分别截屏，记录磁贴顺序、`次日` 语义、按钮可用态、返回路径、是否跨日。
